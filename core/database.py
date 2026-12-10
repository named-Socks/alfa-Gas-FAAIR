import os
import re
import json
import shutil
import subprocess
import unicodedata
from datetime import date, datetime
import mysql.connector
from mysql.connector import Error, pooling
import bcrypt
from core.paths import CONFIG_DIR, DB_CONFIG_PATH, RESPALDOS_DIR
from core.excepciones import (
    AlfaGasError,
    AutenticacionError,
    ConexionBDError,
    ValidacionError,
)
from core.validaciones import (
    validar_capacidad_kg,
    validar_codigo_producto,
    validar_contrasena,
    validar_correo,
    validar_nombre_persona,
    validar_nombre_producto,
    validar_nombre_usuario,
    validar_precio_producto,
    validar_telefono_10_digitos,
    validar_usuario_login,
)


def _normalizar_texto(texto):
    """Convierte a minúsculas y elimina acentos para búsquedas flexibles."""
    if not texto:
        return ""
    nfd = unicodedata.normalize("NFD", str(texto))
    sin_acentos = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return sin_acentos.lower().strip()


def formatear_fecha(valor, formato="%d/%m/%Y"):
    """Convierte una fecha/datetime de MySQL a texto. Si viene vacía devuelve '—'."""
    if not valor:
        return "—"
    if isinstance(valor, str):
        return valor
    return valor.strftime(formato)


def texto_a_fecha(texto):
    """Convierte 'dd/mm/aaaa' a 'aaaa-mm-dd'. Vacío -> None. Inválido -> ValidacionError."""
    texto = texto.strip()
    if not texto:
        return None
    try:
        return datetime.strptime(texto, "%d/%m/%Y").strftime("%Y-%m-%d")
    except ValueError as e:
        raise ValidacionError("Formato de fecha inválido (usa dd/mm/aaaa).", detalle=str(e)) from e


def formatear_cantidad_productos(litros=0, piezas=0):
    """Formatea litros de gas estacionario y piezas de cilindros sin mezclar unidades."""
    l_val = float(litros or 0)
    p_val = float(piezas or 0)
    partes = []
    if l_val > 0:
        partes.append(f"{l_val:,.2f} L")
    if p_val > 0:
        if p_val.is_integer():
            p_int = int(p_val)
            partes.append(f"{p_int:,} {'pza' if p_int == 1 else 'pzas'}")
        else:
            partes.append(f"{p_val:,.2f} pzas")
    return " + ".join(partes) if partes else "0"


def _abreviar_via(texto):
    """Abrevia prefijos comunes de vialidad para ganar espacio en tablas."""
    if not texto:
        return ""
    t = str(texto).strip()
    reemplazos = [
        ("Calle ", ""),
        ("CALLE ", ""),
        ("Avenida ", "Av. "),
        ("AVENIDA ", "Av. "),
        ("Boulevard ", "Blvd. "),
        ("BOULEVARD ", "Blvd. "),
        ("Fraccionamiento ", "Fracc. "),
        ("FRACCIONAMIENTO ", "Fracc. "),
    ]
    for prefijo, corto in reemplazos:
        if t.startswith(prefijo):
            return corto + t[len(prefijo):]
    return t


def armar_direccion(calle_o_fila, num_exterior=None, colonia=None, corto=False):
    """Arma la dirección completa o abreviada desde columnas individuales o un diccionario."""
    if isinstance(calle_o_fila, dict):
        fila = calle_o_fila
        calle = fila.get("calle")
        if not calle:
            return "Sin dirección"
        calle_txt = _abreviar_via(calle) if corto else str(calle).strip()
        num_ext = fila.get("num_exterior") or "S/N"
        num_int = fila.get("num_interior")
        col_txt = fila.get("nombre_colonia") or ""

        partes = [f"{calle_txt} #{num_ext}"]
        if num_int and not corto:
            partes.append(f"Int. {num_int}")
        if col_txt:
            partes.append(f"Col. {col_txt}")
        if not corto:
            cp = fila.get("codigo_postal")
            mun = fila.get("nombre_municipio")
            ent = fila.get("nombre_entidad_fede")
            if cp:
                partes.append(f"C.P. {cp}")
            if mun:
                partes.append(str(mun))
            if ent:
                partes.append(str(ent))
        return ", ".join(partes)

    if not calle_o_fila:
        return "Sin dirección"
    calle_txt = _abreviar_via(calle_o_fila) if corto else str(calle_o_fila).strip()
    num_txt = num_exterior if num_exterior else "S/N"
    if colonia:
        return f"{calle_txt} #{num_txt}, Col. {colonia}"
    return f"{calle_txt} #{num_txt}"


# ----------------------------------------------------------------------
# Clase principal de conexión y operaciones con MySQL
# ----------------------------------------------------------------------
class BaseDatosLocal:
    _pool_contador = 0

    def __init__(self):
        cfg = self._cargar_o_crear_config_bd()
        self.host = os.environ.get("ALFAGAS_DB_HOST", cfg["host"])
        try:
            self.port = int(os.environ.get("ALFAGAS_DB_PORT", cfg["port"]))
        except (TypeError, ValueError):
            self.port = 3306
        self.database = os.environ.get("ALFAGAS_DB_NAME", cfg["database"])
        self.user = os.environ.get("ALFAGAS_DB_USER", cfg["user"])
        self.password = os.environ.get("ALFAGAS_DB_PASSWORD", cfg["password"])
        self.ultimo_error = None
        self._pool = None
        self._cache_zonas = None

        self.carpeta_respaldos = RESPALDOS_DIR
        os.makedirs(self.carpeta_respaldos, exist_ok=True)
        self.archivo_estado_backup = os.path.join(self.carpeta_respaldos, "ultimo_respaldo.json")

    @staticmethod
    def _cargar_o_crear_config_bd():
        """Carga la configuración de conexión MySQL desde config/db_config.json o crea el archivo por defecto."""
        default_cfg = {
            "host": "localhost",
            "port": 3306,
            "database": "faair_alfa_gas",
            "user": "root",
            "password": "",
        }
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            if not os.path.exists(DB_CONFIG_PATH):
                with open(DB_CONFIG_PATH, "w", encoding="utf-8") as f:
                    json.dump(default_cfg, f, ensure_ascii=False, indent=2)
                return default_cfg
            with open(DB_CONFIG_PATH, "r", encoding="utf-8") as f:
                datos = json.load(f)
            if not isinstance(datos, dict):
                return default_cfg
            for k, v in default_cfg.items():
                datos.setdefault(k, v)
            return datos
        except Exception:
            return default_cfg

    def _obtener_pool(self):
        if self._pool is None:
            BaseDatosLocal._pool_contador += 1
            self._pool = pooling.MySQLConnectionPool(
                pool_name=f"alfagas_pool_{BaseDatosLocal._pool_contador}",
                pool_size=6,
                pool_reset_session=True,
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                use_pure=True,
            )
        return self._pool

    def conectar(self, lanzar_error=False):
        """Obtiene una conexión reutilizable del pool de MySQL."""
        self.ultimo_error = None
        try:
            conexion = self._obtener_pool().get_connection()
            if not conexion.is_connected():
                conexion.reconnect(attempts=1, delay=0)
            if conexion.is_connected():
                return conexion
            if lanzar_error:
                raise ConexionBDError("No se pudo establecer conexión con MySQL.")
            return None
        except Error as e:
            self._pool = None
            self.ultimo_error = e
            print(f"Error al conectar a MySQL: {e}")
            if lanzar_error:
                raise ConexionBDError("No se pudo conectar a la base de datos.", detalle=str(e)) from e
            return None

    def invalidar_cache_zonas(self):
        """Limpia la caché del catálogo geográfico para recargarla en la próxima consulta."""
        self._cache_zonas = None

    def obtener_catalogo_zonas(self, forzar=False):
        """Carga en caché el catálogo jerárquico (Estado → Ciudad → Colonia → Calle).

        Realiza solo 2 consultas SQL y mantiene las relaciones exactas de la BD
        en memoria para filtrado en cascada instantáneo y bidireccional.
        """
        if self._cache_zonas is not None and not forzar:
            return self._cache_zonas

        filas_geo = self.consultar(
            """
            SELECT
                ef.id_entidad_fede,
                ef.nombre_entidad_fede AS estado,
                m.id_municipio,
                m.nombre_municipio AS municipio,
                col.id_colonia,
                col.nombre_colonia AS colonia
            FROM entidad_federativa ef
            LEFT JOIN municipio m ON m.id_entidad_fede = ef.id_entidad_fede
            LEFT JOIN colonia col ON col.id_municipio = m.id_municipio
            ORDER BY ef.nombre_entidad_fede, m.nombre_municipio, col.nombre_colonia
            """
        )

        filas_calles = self.consultar(
            """
            SELECT DISTINCT
                ef.nombre_entidad_fede AS estado,
                m.nombre_municipio AS municipio,
                col.nombre_colonia AS colonia,
                TRIM(d.calle) AS calle
            FROM direccion d
            INNER JOIN colonia col ON col.id_colonia = d.id_colonia
            INNER JOIN municipio m ON m.id_municipio = col.id_municipio
            INNER JOIN entidad_federativa ef ON ef.id_entidad_fede = m.id_entidad_fede
            WHERE d.calle IS NOT NULL AND TRIM(d.calle) <> ''
            ORDER BY ef.nombre_entidad_fede, m.nombre_municipio, col.nombre_colonia, calle
            """
        )

        estados_ids = {}
        municipios_por_estado = {}
        colonias_por_estado_mun = {}
        relaciones_geo = []
        relaciones_calles = []

        for r in filas_geo:
            est = r.get("estado")
            mun = r.get("municipio")
            col = r.get("colonia")
            if est:
                estados_ids[est] = r.get("id_entidad_fede")
                municipios_por_estado.setdefault(est, {})
            if est and mun:
                municipios_por_estado[est][mun] = r.get("id_municipio")
                colonias_por_estado_mun.setdefault((est, mun), {})
            if est and mun and col:
                colonias_por_estado_mun[(est, mun)][col] = r.get("id_colonia")
            relaciones_geo.append((est, mun, col))

        for r in filas_calles:
            est = r.get("estado")
            mun = r.get("municipio")
            col = r.get("colonia")
            calle = r.get("calle")
            if est and mun and col and calle:
                relaciones_calles.append((est, mun, col, calle))

        self._cache_zonas = {
            "estados_ids": estados_ids,
            "municipios_por_estado": municipios_por_estado,
            "colonias_por_estado_mun": colonias_por_estado_mun,
            "relaciones_geo": relaciones_geo,
            "relaciones_calles": relaciones_calles,
        }
        return self._cache_zonas

    def consultar(self, query, parametros=None):
        """Ejecuta consultas SELECT y devuelve una lista de diccionarios."""
        conexion = self.conectar()
        if conexion:
            cursor = conexion.cursor(dictionary=True)
            try:
                if parametros:
                    cursor.execute(query, parametros)
                else:
                    cursor.execute(query)
                return cursor.fetchall()
            except Error as e:
                print(f"Error en consulta SELECT: {e}")
                return []
            finally:
                cursor.close()
                conexion.close()
        return []

    def ejecutar(self, query, parametros=None):
        """Ejecuta comandos INSERT, UPDATE o DELETE."""
        conexion = self.conectar()
        if conexion:
            cursor = conexion.cursor()
            try:
                if parametros:
                    cursor.execute(query, parametros)
                else:
                    cursor.execute(query)
                conexion.commit()
                q_low = (query or "").lower()
                if any(t in q_low for t in ("direccion", "colonia", "municipio", "entidad_federativa")):
                    self.invalidar_cache_zonas()
                return cursor.lastrowid
            except Error as e:
                print(f"Error al ejecutar instrucción DML: {e}")
                conexion.rollback()
                return None
            finally:
                cursor.close()
                conexion.close()
        return None

    def crear_pedido_con_detalle(
        self,
        id_cliente,
        id_sucursal,
        id_direccion_entrega,
        id_producto,
        id_precio,
        cantidad,
        precio_unitario,
        metodo_pago="EFECTIVO",
        estado_pedido="REGISTRADO",
        origen_pedido="ADMIN",
        marcar_entregado_ahora=False,
    ):
        """Inserta pedido y detalle_pedido en una sola transacción atómica con folio único."""
        conexion = self.conectar()
        if not conexion:
            return False, None, None, "No se pudo conectar a la base de datos."

        cursor = conexion.cursor()
        try:
            cursor.execute("SELECT folio FROM pedido ORDER BY id_pedido DESC LIMIT 50")
            mayor = 0
            for (folio_ex,) in cursor.fetchall():
                m = re.search(r"(\d+)$", str(folio_ex or ""))
                if m:
                    mayor = max(mayor, int(m.group(1)))

            num = mayor + 1
            id_pedido = None
            folio = None

            for _ in range(15):
                while True:
                    candidato = f"PED-{num:04d}"
                    cursor.execute("SELECT 1 FROM pedido WHERE folio = %s LIMIT 1", (candidato,))
                    if not cursor.fetchone():
                        break
                    num += 1

                try:
                    if marcar_entregado_ahora or estado_pedido == "ENTREGADO":
                        cursor.execute(
                            """
                            INSERT INTO pedido (
                                folio, id_cliente, id_sucursal, id_direccion_entrega,
                                metodo_pago, estado_pedido, origen_pedido, fecha_entrega_real
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
                            """,
                            (
                                candidato,
                                id_cliente,
                                id_sucursal,
                                id_direccion_entrega,
                                metodo_pago,
                                estado_pedido,
                                origen_pedido,
                            ),
                        )
                    else:
                        cursor.execute(
                            """
                            INSERT INTO pedido (
                                folio, id_cliente, id_sucursal, id_direccion_entrega,
                                metodo_pago, estado_pedido, origen_pedido
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                            """,
                            (
                                candidato,
                                id_cliente,
                                id_sucursal,
                                id_direccion_entrega,
                                metodo_pago,
                                estado_pedido,
                                origen_pedido,
                            ),
                        )
                    id_pedido = cursor.lastrowid
                    folio = candidato
                    break
                except Error as e_dup:
                    if getattr(e_dup, "errno", None) == 1062 and "uk_pedido_folio" in str(e_dup):
                        num += 1
                        continue
                    raise

            if not id_pedido:
                conexion.rollback()
                return False, None, None, "No se pudo generar un folio único para el pedido."

            cursor.execute(
                """
                INSERT INTO detalle_pedido (
                    id_pedido, id_producto, id_precio, cantidad_litros, precio_unitario
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (id_pedido, id_producto, id_precio, cantidad, precio_unitario),
            )

            conexion.commit()
            return True, id_pedido, folio, None
        except Error as e:
            conexion.rollback()
            print(f"Error al crear pedido atómico en MySQL: {e}")
            return False, None, None, f"Error al registrar pedido en MySQL: {e}"
        finally:
            cursor.close()
            conexion.close()

    def _comprobar_password(self, contrasena_plana, pass_bd):
        """Compara una contraseña escrita contra texto plano o hash bcrypt."""
        pass_bd = pass_bd or ""
        if pass_bd.startswith("$2"):
            try:
                return bcrypt.checkpw(
                    contrasena_plana.encode("utf-8"),
                    pass_bd.encode("utf-8")
                )
            except ValueError:
                return False
        return contrasena_plana == pass_bd

    def autenticar_admin(self, usuario, contrasena_plana):
        """Valida credenciales (distinguiendo mayúsculas/minúsculas en el usuario) y propaga excepciones si falla."""
        usuario, contrasena_plana = validar_usuario_login(usuario, contrasena_plana)

        conexion = self.conectar(lanzar_error=True)
        cursor = conexion.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT id_adm, id_adm AS id_administrador,
                       nombre_adm, nombre_adm AS nombre_completo,
                       nombre_usuario_adm, id_sucursal, password
                FROM administrador
                WHERE BINARY nombre_usuario_adm = %s AND activo_adm = 1
                """,
                (usuario,)
            )
            fila = cursor.fetchone()
        except Error as e:
            self.ultimo_error = e
            raise ConexionBDError("Error al consultar el usuario en MySQL.", detalle=str(e)) from e
        finally:
            cursor.close()
            conexion.close()

        if (
            not fila
            or fila["nombre_usuario_adm"] != usuario
            or not self._comprobar_password(contrasena_plana, fila["password"])
        ):
            raise AutenticacionError("Usuario o contraseña incorrectos (respeta mayúsculas y minúsculas).")

        return fila

    def verificar_login(self, usuario, contrasena_plana):
        """Valida usuario y contraseña devolviendo (valido, datos)."""
        try:
            fila = self.autenticar_admin(usuario, contrasena_plana)
            return True, fila
        except AlfaGasError:
            return False, None

    def obtener_info_admin(self, identificador):
        """Obtiene datos del administrador activo."""
        if not identificador:
            return None
        query = """
            SELECT id_adm, nombre_adm, nombre_usuario_adm, id_sucursal
            FROM administrador
            WHERE activo_adm = 1 AND (nombre_adm = %s OR nombre_usuario_adm = %s)
            LIMIT 1
        """
        resultado = self.consultar(query, (identificador, identificador))
        return resultado[0] if resultado else None

    def es_admin_general(self, identificador):
        """Devuelve True si la cuenta es el Administrador General (id_adm=1 o sin sucursal fija)."""
        info = self.obtener_info_admin(identificador)
        if not info:
            return False
        return info["id_adm"] == 1 or info["id_sucursal"] is None

    def obtener_sucursales(self):
        """Lista las sucursales activas registradas."""
        return self.consultar(
            "SELECT id_sucursal, nombre_sucursal FROM sucursal WHERE activa_sucursal = 1 ORDER BY id_sucursal ASC"
        )

    def obtener_administradores(self):
        """Lista todos los administradores con su sucursal asignada (activos e inactivos)."""
        query = """
            SELECT
                a.id_adm,
                a.id_sucursal,
                s.nombre_sucursal,
                a.nombre_adm,
                a.correo_adm,
                a.numero_adm,
                a.nombre_usuario_adm,
                a.activo_adm
            FROM administrador a
            LEFT JOIN sucursal s ON s.id_sucursal = a.id_sucursal
            ORDER BY a.id_adm ASC
        """
        return self.consultar(query)

    def crear_administrador(self, nombre_completo, nombre_usuario, telefono, correo, contrasena, id_sucursal):
        """Crea un nuevo administrador con contraseña encriptada en bcrypt."""
        conexion = None
        cursor = None
        try:
            nombre_completo = validar_nombre_persona(nombre_completo, campo="nombre completo")
            nombre_usuario = validar_nombre_usuario(nombre_usuario)
            telefono = validar_telefono_10_digitos(telefono, campo="teléfono")
            correo = validar_correo(correo, obligatorio=False)
            contrasena = validar_contrasena(contrasena, campo="contraseña")

            conexion = self.conectar(lanzar_error=True)
            cursor = conexion.cursor(dictionary=True)

            cursor.execute(
                "SELECT id_adm FROM administrador WHERE nombre_usuario_adm = %s LIMIT 1",
                (nombre_usuario,)
            )
            if cursor.fetchone():
                raise ValidacionError(f"El usuario '{nombre_usuario}' ya existe.")

            cursor.execute(
                "SELECT id_adm FROM administrador WHERE numero_adm = %s LIMIT 1",
                (telefono,)
            )
            if cursor.fetchone():
                raise ValidacionError(f"El teléfono '{telefono}' ya está registrado en otro administrador.")

            if correo:
                cursor.execute(
                    "SELECT id_adm FROM administrador WHERE correo_adm = %s LIMIT 1",
                    (correo,)
                )
                if cursor.fetchone():
                    raise ValidacionError(f"El correo '{correo}' ya está registrado en otro administrador.")

            hash_pass = bcrypt.hashpw(
                contrasena.encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")

            cursor.execute(
                """
                INSERT INTO administrador (
                    nombre_adm, nombre_usuario_adm, numero_adm,
                    correo_adm, password, id_sucursal, activo_adm
                )
                VALUES (%s, %s, %s, %s, %s, %s, 1)
                """,
                (nombre_completo, nombre_usuario, telefono, correo or None, hash_pass, id_sucursal)
            )
            conexion.commit()
            return True, f"El administrador '{nombre_usuario}' se registró correctamente."
        except AlfaGasError as e:
            return False, str(e)
        except Error as e:
            if conexion:
                conexion.rollback()
            return False, f"Error al registrar administrador en MySQL: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion:
                conexion.close()

    def actualizar_administrador(
        self,
        id_adm,
        nombre_completo,
        nombre_usuario,
        telefono,
        correo,
        id_sucursal,
        activo_adm,
        nueva_contrasena=None,
        id_adm_sesion=None,
    ):
        """Actualiza los datos, sucursal/rol, estatus y opcionalmente contraseña de un administrador."""
        conexion = None
        cursor = None
        try:
            nombre_completo = validar_nombre_persona(nombre_completo, campo="nombre completo")
            nombre_usuario = validar_nombre_usuario(nombre_usuario)
            telefono = validar_telefono_10_digitos(telefono, campo="teléfono")
            correo = validar_correo(correo, obligatorio=False)
            activo_val = 1 if int(activo_adm) == 1 else 0

            pass_limpia = (nueva_contrasena or "")
            if pass_limpia:
                pass_limpia = validar_contrasena(pass_limpia, campo="nueva contraseña")

            if id_adm == 1 and activo_val == 0:
                raise ValidacionError("No se puede desactivar la cuenta del Administrador General principal.")
            if id_adm == 1 and id_sucursal is not None:
                raise ValidacionError("El Administrador General principal debe mantener acceso a todas las sucursales.")
            if id_adm_sesion is not None and id_adm == id_adm_sesion:
                if activo_val == 0:
                    raise ValidacionError("No puedes desactivar tu propia cuenta mientras tienes la sesión iniciada.")
                if id_sucursal is not None:
                    raise ValidacionError(
                        "No puedes cambiar tu propio rol a Administrador de Sucursal desde tu sesión actual."
                    )

            conexion = self.conectar(lanzar_error=True)
            cursor = conexion.cursor(dictionary=True)

            cursor.execute("SELECT id_adm FROM administrador WHERE id_adm = %s LIMIT 1", (id_adm,))
            if not cursor.fetchone():
                raise ValidacionError("No se encontró el administrador seleccionado en la base de datos.")

            cursor.execute(
                "SELECT id_adm FROM administrador WHERE nombre_usuario_adm = %s AND id_adm <> %s LIMIT 1",
                (nombre_usuario, id_adm)
            )
            if cursor.fetchone():
                raise ValidacionError(f"El usuario '{nombre_usuario}' ya está en uso por otro administrador.")

            cursor.execute(
                "SELECT id_adm FROM administrador WHERE numero_adm = %s AND id_adm <> %s LIMIT 1",
                (telefono, id_adm)
            )
            if cursor.fetchone():
                raise ValidacionError(f"El teléfono '{telefono}' ya está registrado en otro administrador.")

            if correo:
                cursor.execute(
                    "SELECT id_adm FROM administrador WHERE correo_adm = %s AND id_adm <> %s LIMIT 1",
                    (correo, id_adm)
                )
                if cursor.fetchone():
                    raise ValidacionError(f"El correo '{correo}' ya está registrado en otro administrador.")

            if pass_limpia:
                hash_pass = bcrypt.hashpw(
                    pass_limpia.encode("utf-8"),
                    bcrypt.gensalt()
                ).decode("utf-8")
                cursor.execute(
                    """
                    UPDATE administrador
                    SET nombre_adm = %s,
                        nombre_usuario_adm = %s,
                        numero_adm = %s,
                        correo_adm = %s,
                        id_sucursal = %s,
                        activo_adm = %s,
                        password = %s
                    WHERE id_adm = %s
                    """,
                    (
                        nombre_completo,
                        nombre_usuario,
                        telefono,
                        correo or None,
                        id_sucursal,
                        activo_val,
                        hash_pass,
                        id_adm,
                    )
                )
            else:
                cursor.execute(
                    """
                    UPDATE administrador
                    SET nombre_adm = %s,
                        nombre_usuario_adm = %s,
                        numero_adm = %s,
                        correo_adm = %s,
                        id_sucursal = %s,
                        activo_adm = %s
                    WHERE id_adm = %s
                    """,
                    (
                        nombre_completo,
                        nombre_usuario,
                        telefono,
                        correo or None,
                        id_sucursal,
                        activo_val,
                        id_adm,
                    )
                )

            conexion.commit()
            return True, f"Los datos del administrador '{nombre_usuario}' se actualizaron correctamente."
        except AlfaGasError as e:
            return False, str(e)
        except Error as e:
            if conexion:
                conexion.rollback()
            return False, f"Error al actualizar administrador en MySQL: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion:
                conexion.close()

    def cambiar_estatus_administrador(self, id_adm, nuevo_activo, id_adm_sesion=None):
        """Activa o desactiva la cuenta de un administrador existente."""
        conexion = None
        cursor = None
        try:
            activo_val = 1 if int(nuevo_activo) == 1 else 0

            if id_adm == 1 and activo_val == 0:
                raise ValidacionError("No se puede desactivar la cuenta del Administrador General principal.")
            if id_adm_sesion is not None and id_adm == id_adm_sesion and activo_val == 0:
                raise ValidacionError("No puedes desactivar tu propia cuenta mientras tienes la sesión iniciada.")

            conexion = self.conectar(lanzar_error=True)
            cursor = conexion.cursor(dictionary=True)

            cursor.execute(
                "SELECT id_adm, nombre_usuario_adm, activo_adm FROM administrador WHERE id_adm = %s LIMIT 1",
                (id_adm,)
            )
            admin = cursor.fetchone()
            if not admin:
                raise ValidacionError("No se encontró el administrador seleccionado.")

            if int(admin["activo_adm"]) == activo_val:
                estado_txt = "activo" if activo_val == 1 else "inactivo"
                return True, f"El administrador '{admin['nombre_usuario_adm']}' ya se encuentra {estado_txt}."

            cursor.execute(
                "UPDATE administrador SET activo_adm = %s WHERE id_adm = %s",
                (activo_val, id_adm)
            )
            conexion.commit()
            accion = "activó" if activo_val == 1 else "desactivó"
            return True, f"Se {accion} la cuenta del administrador '{admin['nombre_usuario_adm']}'."
        except AlfaGasError as e:
            return False, str(e)
        except Error as e:
            if conexion:
                conexion.rollback()
            return False, f"Error al cambiar estatus del administrador en MySQL: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion:
                conexion.close()

    def cambiar_contrasena_admin(self, identificador, contrasena_actual, contrasena_nueva):
        """Verifica la contraseña actual y guarda la nueva encriptada con bcrypt."""
        conexion = None
        cursor = None
        try:
            conexion = self.conectar(lanzar_error=True)
            cursor = conexion.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT id_adm, password
                FROM administrador
                WHERE activo_adm = 1 AND (nombre_adm = %s OR nombre_usuario_adm = %s)
                LIMIT 1
                """,
                (identificador, identificador)
            )
            admin = cursor.fetchone()
            if not admin:
                raise AutenticacionError("No se encontró el usuario administrador en la base de datos.")

            if not self._comprobar_password(contrasena_actual, admin["password"]):
                raise AutenticacionError("La contraseña actual es incorrecta.")

            if contrasena_actual == contrasena_nueva:
                raise ValidacionError("La nueva contraseña debe ser diferente a la actual.")

            nuevo_hash = bcrypt.hashpw(
                contrasena_nueva.encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")

            cursor.execute(
                "UPDATE administrador SET password = %s WHERE id_adm = %s",
                (nuevo_hash, admin["id_adm"])
            )
            conexion.commit()
            return True, "La contraseña se actualizó correctamente."
        except AlfaGasError as e:
            return False, str(e)
        except Error as e:
            if conexion:
                conexion.rollback()
            return False, f"Error al actualizar la contraseña en MySQL: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion:
                conexion.close()

    def obtener_precio_vigente(self):
        """Devuelve el precio vigente de Gas LP Estacionario."""
        query = """
            SELECT pp.precio_producto
            FROM precio_producto pp
            JOIN producto pr ON pr.id_producto = pp.id_producto
            WHERE pr.tipo_producto = 'GAS_ESTACIONARIO'
              AND pr.activo_producto = 1
              AND pp.activo = 1
              AND pp.fecha_inicio <= CURDATE()
              AND (pp.fecha_fin IS NULL OR pp.fecha_fin >= CURDATE())
            ORDER BY pp.fecha_inicio DESC, pp.id_precio DESC
            LIMIT 1
        """
        resultado = self.consultar(query)
        return resultado[0]["precio_producto"] if resultado else None

    def _obtener_id_admin(self, cursor, nombre_admin):
        if not nombre_admin:
            return None
        cursor.execute(
            "SELECT id_adm FROM administrador WHERE nombre_adm = %s OR nombre_usuario_adm = %s LIMIT 1",
            (nombre_admin, nombre_admin)
        )
        adm = cursor.fetchone()
        return adm["id_adm"] if adm else None

    def actualizar_precio_gas(self, nuevo_precio, nombre_admin=None):
        """Actualiza el precio vigente de Gas LP Estacionario."""
        try:
            nuevo_precio = validar_precio_producto(nuevo_precio, tipo_producto="GAS_ESTACIONARIO")
        except ValidacionError as e:
            return False, str(e)

        conexion = self.conectar()
        if not conexion:
            return False, "No se pudo conectar a la base de datos."

        cursor = conexion.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id_producto FROM producto WHERE tipo_producto = 'GAS_ESTACIONARIO' AND activo_producto = 1 LIMIT 1"
            )
            prod = cursor.fetchone()
            if not prod:
                return False, "No se encontró el producto de Gas LP Estacionario en la base de datos."
            id_producto = prod["id_producto"]
            id_adm = self._obtener_id_admin(cursor, nombre_admin)

            cursor.execute(
                """
                UPDATE precio_producto
                SET activo = 0,
                    fecha_fin = CASE
                        WHEN fecha_fin IS NULL AND fecha_inicio < CURDATE()
                            THEN DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                        ELSE fecha_fin
                    END
                WHERE id_producto = %s
                  AND activo = 1
                  AND COALESCE(fecha_fin, '9999-12-31') >= CURDATE()
                  AND fecha_inicio <= '9999-12-31'
                """,
                (id_producto,)
            )
            cursor.execute(
                """
                INSERT INTO precio_producto (id_producto, precio_producto, fecha_inicio, fecha_fin, activo, id_adm)
                VALUES (%s, %s, CURDATE(), NULL, 1, %s)
                """,
                (id_producto, nuevo_precio, id_adm)
            )

            conexion.commit()
            return True, f"El nuevo precio de ${nuevo_precio:.2f} por litro quedó guardado."
        except Error as e:
            conexion.rollback()
            return False, f"Error al guardar el precio en MySQL: {e}"
        finally:
            cursor.close()
            conexion.close()

    def obtener_productos_y_precios(self, solo_vigentes=True):
        """Consulta el catálogo de productos y su historial de precios."""
        where_extra = (
            "WHERE pr.activo_producto = 1 AND (pp.id_precio IS NULL OR pp.activo = 1)"
            if solo_vigentes else ""
        )
        query = f"""
            SELECT
                pr.id_producto,
                pr.codigo_producto,
                pr.nombre_producto,
                pr.tipo_producto,
                pr.capacidad_kg,
                pr.activo_producto,
                pp.id_precio,
                pp.precio_producto,
                pp.fecha_inicio,
                pp.fecha_fin,
                pp.activo,
                adm.nombre_adm
            FROM producto pr
            LEFT JOIN precio_producto pp ON pp.id_producto = pr.id_producto
            LEFT JOIN administrador adm ON adm.id_adm = pp.id_adm
            {where_extra}
            ORDER BY pr.id_producto ASC, pp.activo DESC, pp.fecha_inicio ASC, pp.id_precio DESC
        """
        return self.consultar(query)

    def registrar_precio_producto(self, id_producto, nuevo_precio, nombre_admin=None, fecha_inicio=None, fecha_fin=None):
        """Desactiva los precios activos que se traslapen con el rango y registra el nuevo precio activo."""
        f_inicio = fecha_inicio or date.today().strftime("%Y-%m-%d")
        f_fin = fecha_fin if fecha_fin else None
        if f_fin and f_fin < f_inicio:
            return False, "La fecha de fin no puede ser menor que la fecha de inicio."

        conexion = self.conectar()
        if not conexion:
            return False, "No se pudo conectar a la base de datos."

        cursor = conexion.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT tipo_producto FROM producto WHERE id_producto = %s LIMIT 1",
                (id_producto,)
            )
            prod_info = cursor.fetchone()
            tipo_prod = prod_info["tipo_producto"] if prod_info else "CILINDRO_PORTATIL"
            try:
                nuevo_precio = validar_precio_producto(nuevo_precio, tipo_producto=tipo_prod)
            except ValidacionError as e:
                return False, str(e)

            id_adm = self._obtener_id_admin(cursor, nombre_admin)
            f_fin_cmp = f_fin or "9999-12-31"

            # Marcar como inactivos los precios activos cuyo rango se entrelaza con el nuevo rango
            cursor.execute(
                """
                UPDATE precio_producto
                SET activo = 0,
                    fecha_fin = CASE
                        WHEN fecha_fin IS NULL AND fecha_inicio < %s
                            THEN DATE_SUB(%s, INTERVAL 1 DAY)
                        ELSE fecha_fin
                    END
                WHERE id_producto = %s
                  AND activo = 1
                  AND fecha_inicio <= %s
                  AND COALESCE(fecha_fin, '9999-12-31') >= %s
                """,
                (f_inicio, f_inicio, id_producto, f_fin_cmp, f_inicio)
            )
            desactivados = cursor.rowcount

            cursor.execute(
                """
                INSERT INTO precio_producto (id_producto, precio_producto, fecha_inicio, fecha_fin, activo, id_adm)
                VALUES (%s, %s, %s, %s, 1, %s)
                """,
                (id_producto, nuevo_precio, f_inicio, f_fin, id_adm)
            )
            conexion.commit()
            extra = f" ({desactivados} precio(s) anterior(es) marcado(s) como inactivo(s))" if desactivados else ""
            return True, f"Precio actualizado a ${nuevo_precio:,.2f}{extra}."
        except Error as e:
            conexion.rollback()
            return False, f"Error al actualizar precio: {e}"
        finally:
            cursor.close()
            conexion.close()

    def desactivar_precio_producto(self, id_precio):
        """Marca un registro de precio como inactivo (activo = 0)."""
        conexion = self.conectar()
        if not conexion:
            return False, "No se pudo conectar a la base de datos."

        cursor = conexion.cursor()
        try:
            cursor.execute(
                "UPDATE precio_producto SET activo = 0 WHERE id_precio = %s AND activo = 1",
                (id_precio,)
            )
            conexion.commit()
            if cursor.rowcount == 0:
                return False, "El precio ya estaba inactivo o no existe."
            return True, "El precio se marcó como inactivo."
        except Error as e:
            conexion.rollback()
            return False, f"Error al desactivar precio: {e}"
        finally:
            cursor.close()
            conexion.close()

    def crear_producto(
        self,
        codigo_producto,
        nombre_producto,
        tipo_producto,
        capacidad_kg=None,
        precio_inicial=None,
        fecha_inicio=None,
        fecha_fin=None,
        nombre_admin=None
    ):
        """Da de alta un nuevo producto y opcionalmente registra su precio inicial activo."""
        try:
            codigo = validar_codigo_producto(codigo_producto)
            nombre = validar_nombre_producto(nombre_producto)
            if tipo_producto not in ("GAS_ESTACIONARIO", "CILINDRO_PORTATIL"):
                raise ValidacionError("Tipo de producto inválido.")
            if tipo_producto == "CILINDRO_PORTATIL":
                capacidad_kg = validar_capacidad_kg(capacidad_kg)
            else:
                capacidad_kg = None
            if precio_inicial is not None:
                precio_inicial = validar_precio_producto(precio_inicial, tipo_producto=tipo_producto)
        except ValidacionError as e:
            return False, str(e)

        f_inicio = fecha_inicio or date.today().strftime("%Y-%m-%d")
        f_fin = fecha_fin if fecha_fin else None
        if precio_inicial is not None and f_fin and f_fin < f_inicio:
            return False, "La fecha de fin no puede ser menor que la fecha de inicio."

        conexion = self.conectar()
        if not conexion:
            return False, "No se pudo conectar a la base de datos."

        cursor = conexion.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id_producto FROM producto WHERE UPPER(codigo_producto) = %s LIMIT 1",
                (codigo,)
            )
            if cursor.fetchone():
                return False, f"Ya existe un producto registrado con el código '{codigo}'."

            cursor.execute(
                """
                INSERT INTO producto (codigo_producto, nombre_producto, tipo_producto, capacidad_kg, activo_producto)
                VALUES (%s, %s, %s, %s, 1)
                """,
                (codigo, nombre, tipo_producto, capacidad_kg)
            )
            id_producto = cursor.lastrowid

            if precio_inicial is not None:
                id_adm = self._obtener_id_admin(cursor, nombre_admin)
                cursor.execute(
                    """
                    INSERT INTO precio_producto (id_producto, precio_producto, fecha_inicio, fecha_fin, activo, id_adm)
                    VALUES (%s, %s, %s, %s, 1, %s)
                    """,
                    (id_producto, precio_inicial, f_inicio, f_fin, id_adm)
                )

            conexion.commit()
            return True, f"Producto '{nombre}' ({codigo}) registrado correctamente."
        except Error as e:
            conexion.rollback()
            return False, f"Error al registrar producto: {e}"
        finally:
            cursor.close()
            conexion.close()

    def _buscar_mysqldump(self):
        for herramienta in ("mysqldump", "mariadb-dump"):
            ruta = shutil.which(herramienta)
            if ruta:
                return ruta
        rutas_conocidas = (
            r"C:\xampp\mysql\bin\mysqldump.exe",
            r"C:\xampp\mysql\bin\mariadb-dump.exe",
            r"C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqldump.exe",
            r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe",
            r"C:\Program Files\MariaDB 11.4\bin\mariadb-dump.exe",
            r"C:\Program Files\MariaDB 10.11\bin\mariadb-dump.exe",
            r"C:\Program Files\MariaDB 10.4\bin\mysqldump.exe",
            "/opt/lampp/bin/mysqldump",
            "/opt/lampp/bin/mariadb-dump",
        )
        for ruta_xampp in rutas_conocidas:
            if os.path.exists(ruta_xampp):
                return ruta_xampp
        return None

    def generar_respaldo(self, ruta_destino):
        mysqldump = self._buscar_mysqldump()
        if not mysqldump:
            return False, "No se encontró 'mysqldump' ni 'mariadb-dump' en la computadora."

        comando = [
            mysqldump,
            f"-h{self.host}",
            f"-P{self.port}",
            f"-u{self.user}",
            "--triggers",
            "--single-transaction",
            self.database,
        ]
        if self.password:
            comando.insert(4, f"-p{self.password}")

        try:
            with open(ruta_destino, "w", encoding="utf-8") as archivo_sql:
                resultado = subprocess.run(
                    comando,
                    stdout=archivo_sql,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=False
                )

            if resultado.returncode != 0:
                if os.path.exists(ruta_destino):
                    os.remove(ruta_destino)
                return False, f"Error de MySQL al respaldar:\n{resultado.stderr}"

            fecha_str = datetime.now().strftime("%d/%m/%Y %H:%M")
            with open(self.archivo_estado_backup, "w", encoding="utf-8") as f:
                json.dump({"fecha": fecha_str, "archivo": ruta_destino}, f, ensure_ascii=False, indent=2)

            return True, ruta_destino
        except Exception as e:
            if os.path.exists(ruta_destino):
                os.remove(ruta_destino)
            return False, f"Error inesperado al crear el respaldo: {e}"

    def obtener_fecha_ultimo_respaldo(self):
        if os.path.exists(self.archivo_estado_backup):
            try:
                with open(self.archivo_estado_backup, "r", encoding="utf-8") as f:
                    return json.load(f).get("fecha")
            except Exception:
                return None
        return None
