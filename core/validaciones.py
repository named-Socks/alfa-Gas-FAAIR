"""Validaciones centralizadas de tipos de dato, formatos y montos máximos para Alfa Gas."""

import math
import re
from core.excepciones import ValidacionError

# ----------------------------------------------------------------------
# Límites máximos de cantidades y montos
# ----------------------------------------------------------------------
MAX_LITROS_PEDIDO = 5000.00      # Litros máximos por pedido de gas estacionario
MAX_PIEZAS_PEDIDO = 100          # Piezas máximas por pedido de cilindros portátiles
MAX_MONTO_PEDIDO = 500000.00     # Monto total máximo permitido por pedido ($ MXN)

MAX_PRECIO_GAS_LITRO = 500.00    # Precio máximo permitido por litro de gas ($ MXN)
MAX_PRECIO_CILINDRO = 10000.00   # Precio máximo permitido por cilindro ($ MXN)
MAX_CAPACIDAD_KG = 500.00        # Capacidad máxima permitida por cilindro (kg)


def validar_usuario_login(usuario, contrasena):
    """Valida tipo de dato y longitud de credenciales en inicio de sesión."""
    if not isinstance(usuario, str) or not isinstance(contrasena, str):
        raise ValidacionError("El usuario y la contraseña deben ser texto válido.")

    usuario_limpio = usuario.strip()
    if not usuario_limpio or not contrasena:
        raise ValidacionError("Escribe tu usuario y contraseña.")
    if len(usuario_limpio) > 20:
        raise ValidacionError("El usuario no puede superar 20 caracteres.")
    if any(c.isspace() for c in usuario_limpio):
        raise ValidacionError("El nombre de usuario no puede contener espacios.")
    if len(contrasena) > 64:
        raise ValidacionError("La contraseña no puede superar 64 caracteres.")
    return usuario_limpio, contrasena


def validar_nombre_persona(valor, campo="nombre", max_len=150, permitir_numeros=False):
    """Valida un nombre de persona o razón social."""
    texto = (valor or "").strip()
    if not texto:
        raise ValidacionError(f"Escribe el {campo}.")
    if len(texto) < 2:
        raise ValidacionError(f"El {campo} debe tener al menos 2 caracteres.")
    if len(texto) > max_len:
        raise ValidacionError(f"El {campo} no puede superar {max_len} caracteres.")

    patron = (
        r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 .,'&\-]+$"
        if permitir_numeros
        else r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ .'-]+$"
    )
    if not re.fullmatch(patron, texto) or not re.search(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]", texto):
        raise ValidacionError(
            f"El {campo} contiene caracteres inválidos; usa solo letras y espacios."
        )
    return texto


def validar_telefono_10_digitos(valor, campo="teléfono", obligatorio=True):
    """Valida que un teléfono sea numérico de exactamente 10 dígitos."""
    texto = (valor or "").strip()
    if not texto:
        if obligatorio:
            raise ValidacionError(f"Escribe el {campo} (10 dígitos numéricos).")
        return ""
    if not texto.isdigit():
        raise ValidacionError(f"El {campo} debe contener únicamente dígitos numéricos (sin letras ni símbolos).")
    if len(texto) != 10:
        raise ValidacionError(f"El {campo} debe tener exactamente 10 dígitos (ej. 4491234567).")
    return texto


def validar_correo(valor, obligatorio=False, max_len=120):
    """Valida formato de correo electrónico."""
    texto = (valor or "").strip()
    if not texto:
        if obligatorio:
            raise ValidacionError("Escribe un correo electrónico.")
        return ""
    if len(texto) > max_len:
        raise ValidacionError(f"El correo electrónico no puede superar {max_len} caracteres.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", texto):
        raise ValidacionError("Ingresa un correo electrónico con formato válido (ej. usuario@dominio.com).")
    return texto


def validar_nombre_usuario(valor):
    """Valida nombre de usuario de administrador (3-20 caracteres, sin espacios)."""
    texto = (valor or "").strip()
    if not texto:
        raise ValidacionError("Escribe el nombre de usuario.")
    if len(texto) < 3 or len(texto) > 20:
        raise ValidacionError("El nombre de usuario debe tener entre 3 y 20 caracteres.")
    if not re.fullmatch(r"[A-Za-z0-9._\-]+", texto):
        raise ValidacionError(
            "El nombre de usuario solo permite letras, números, punto, guión y guión bajo (sin espacios)."
        )
    return texto


def validar_contrasena(valor, campo="contraseña", min_len=5, max_len=64):
    """Valida longitud de contraseña."""
    if not valor:
        raise ValidacionError(f"Escribe la {campo}.")
    if len(valor) < min_len:
        raise ValidacionError(f"La {campo} debe tener al menos {min_len} caracteres.")
    if len(valor) > max_len:
        raise ValidacionError(f"La {campo} no puede superar {max_len} caracteres.")
    return valor


def validar_calle(valor):
    """Valida el nombre de la calle (texto obligatorio, máx. 100 caracteres)."""
    texto = (valor or "").strip()
    if not texto:
        raise ValidacionError("Escribe el nombre de la calle.")
    if len(texto) < 2 or len(texto) > 100:
        raise ValidacionError("La calle debe tener entre 2 y 100 caracteres.")
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 .,#/\-]+", texto) or not re.search(
        r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]", texto
    ):
        raise ValidacionError("Ingresa un nombre de calle válido (debe incluir letras).")
    return texto


def validar_numero_exterior(valor):
    """Valida número exterior (numérico con letra opcional o S/N, máx. 10 caracteres)."""
    texto = (valor or "").strip()
    if not texto:
        raise ValidacionError("Escribe el número exterior (o S/N).")
    if len(texto) > 10:
        raise ValidacionError("El número exterior no puede superar 10 caracteres.")
    if not re.fullmatch(r"(?i)(S/N|\d+[A-Z]?([\-/][A-Z0-9]+)?)", texto):
        raise ValidacionError("El número exterior debe ser numérico (ej. 123, 123-A o S/N).")
    return texto.upper() if texto.upper() == "S/N" else texto


def validar_numero_interior(valor):
    """Valida número interior opcional (alfanumérico, máx. 10 caracteres)."""
    texto = (valor or "").strip()
    if not texto:
        return None
    if len(texto) > 10:
        raise ValidacionError("El número interior no puede superar 10 caracteres.")
    if not re.fullmatch(r"[A-Za-z0-9\-/ ]+", texto):
        raise ValidacionError("El número interior solo acepta letras, números y guiones.")
    return texto


def validar_referencias(valor):
    """Valida referencias de dirección opcionales (máx. 255 caracteres)."""
    texto = (valor or "").strip()
    if not texto:
        return None
    if len(texto) > 255:
        raise ValidacionError("Las referencias no pueden superar 255 caracteres.")
    return texto


def _parsear_numero(texto, mensaje_invalido):
    """Convierte texto a float validando que sea un número real finito."""
    limpio = str(texto or "").strip().replace("$", "").replace(",", "")
    if not limpio:
        raise ValidacionError(mensaje_invalido)
    try:
        valor = float(limpio)
    except ValueError as e:
        raise ValidacionError(mensaje_invalido) from e
    if not math.isfinite(valor):
        raise ValidacionError(mensaje_invalido)
    return valor


def validar_cantidad_pedido(texto_cantidad, tipo_producto, precio_unitario=None):
    """Valida tipo de dato y límite máximo de la cantidad de un pedido."""
    es_gas = (tipo_producto == "GAS_ESTACIONARIO")
    if es_gas:
        cantidad = _parsear_numero(
            texto_cantidad,
            "Ingresa una cantidad numérica válida en litros (ej. 120 o 120.5)."
        )
        if cantidad <= 0:
            raise ValidacionError("La cantidad de litros debe ser mayor a 0.")
        cantidad = round(cantidad, 2)
        if cantidad > MAX_LITROS_PEDIDO:
            raise ValidacionError(
                f"La cantidad máxima permitida por pedido es de {MAX_LITROS_PEDIDO:,.0f} litros."
            )
    else:
        limpio = str(texto_cantidad or "").strip()
        if not limpio:
            raise ValidacionError("Ingresa una cantidad entera válida de piezas (ej. 2).")
        try:
            valor_float = float(limpio)
        except ValueError as e:
            raise ValidacionError("Para cilindros debes ingresar un número entero válido de piezas (ej. 2).") from e
        if not math.isfinite(valor_float) or not valor_float.is_integer():
            raise ValidacionError("Para cilindros la cantidad debe ser un número entero de piezas (sin decimales).")
        cantidad = int(valor_float)
        if cantidad <= 0:
            raise ValidacionError("La cantidad de piezas debe ser mayor a 0.")
        if cantidad > MAX_PIEZAS_PEDIDO:
            raise ValidacionError(
                f"La cantidad máxima permitida por pedido es de {MAX_PIEZAS_PEDIDO} piezas."
            )

    if precio_unitario is not None:
        total = round(float(cantidad) * float(precio_unitario), 2)
        if total > MAX_MONTO_PEDIDO:
            raise ValidacionError(
                f"El monto total del pedido (${total:,.2f}) supera el límite máximo permitido de ${MAX_MONTO_PEDIDO:,.2f}."
            )

    return float(cantidad)


def validar_precio_producto(texto_precio, tipo_producto="CILINDRO_PORTATIL"):
    """Valida tipo de dato y monto máximo de precio para un producto."""
    limpio = str(texto_precio or "").strip().replace("$", "")
    # Permite coma decimal si no hay punto (ej. 11,67)
    if "," in limpio and "." not in limpio:
        limpio = limpio.replace(",", ".")
    else:
        limpio = limpio.replace(",", "")

    valor = _parsear_numero(limpio, "Ingresa un precio numérico válido (ej. 11.67 o 220.00).")
    valor = round(valor, 2)
    if valor <= 0:
        raise ValidacionError("El precio debe ser mayor a $0.00.")

    es_gas = (tipo_producto == "GAS_ESTACIONARIO")
    limite = MAX_PRECIO_GAS_LITRO if es_gas else MAX_PRECIO_CILINDRO
    if valor > limite:
        etiqueta = "por litro de gas estacionario" if es_gas else "para cilindros portátiles"
        raise ValidacionError(
            f"El precio máximo permitido {etiqueta} es de ${limite:,.2f}."
        )
    return valor


def validar_capacidad_kg(texto_capacidad):
    """Valida capacidad en kg para cilindros portátiles."""
    limpio = str(texto_capacidad or "").strip().replace(",", ".")
    valor = _parsear_numero(limpio, "Ingresa una capacidad en kg numérica válida (ej. 30).")
    valor = round(valor, 2)
    if valor <= 0:
        raise ValidacionError("La capacidad en kg debe ser mayor a 0.")
    if valor > MAX_CAPACIDAD_KG:
        raise ValidacionError(
            f"La capacidad máxima permitida para un cilindro es de {MAX_CAPACIDAD_KG:,.0f} kg."
        )
    return valor


def validar_codigo_producto(valor):
    """Valida código de producto (2-8 caracteres alfanuméricos/guiones)."""
    codigo = (valor or "").strip().upper()
    if not codigo:
        raise ValidacionError("Escribe el código del producto.")
    if len(codigo) < 2 or len(codigo) > 8:
        raise ValidacionError("El código del producto debe tener entre 2 y 8 caracteres.")
    if not re.fullmatch(r"[A-Z0-9\-_]+", codigo):
        raise ValidacionError("El código solo puede contener letras, números y guiones (sin espacios).")
    return codigo


def validar_nombre_producto(valor):
    """Valida nombre de producto (3-50 caracteres, debe incluir letras)."""
    nombre = (valor or "").strip()
    if not nombre:
        raise ValidacionError("Escribe el nombre del producto.")
    if len(nombre) < 3 or len(nombre) > 50:
        raise ValidacionError("El nombre del producto debe tener entre 3 y 50 caracteres.")
    if not re.search(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]", nombre):
        raise ValidacionError("El nombre del producto debe incluir letras válidas.")
    return nombre


def validar_phone_number_id(valor):
    """Valida que el Phone Number ID de Meta sea numérico."""
    texto = (valor or "").strip()
    if not texto:
        raise ValidacionError("El Phone Number ID es obligatorio.")
    if not texto.isdigit():
        raise ValidacionError("El Phone Number ID debe contener únicamente dígitos numéricos.")
    if len(texto) > 30:
        raise ValidacionError("El Phone Number ID no puede superar 30 dígitos.")
    return texto


def validar_api_version(valor):
    """Valida formato de versión Graph API (ej. v22.0)."""
    texto = (valor or "").strip()
    if not texto:
        return "v25.0"
    if not re.fullmatch(r"v\d+\.\d+", texto):
        raise ValidacionError("La versión de Graph API debe tener el formato vXX.X (ej. v22.0).")
    return texto
