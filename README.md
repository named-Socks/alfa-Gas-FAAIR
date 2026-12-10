# Alfa Gas (FAAIR) — Sistema Administrativo de Gestión y Predicción de Pedidos de Gas LP

Sistema de escritorio desarrollado en **Python (CustomTkinter + MySQL/MariaDB + Flask)** para la administración integral de sucursales de distribución de Gas LP, combinando gestión operativa, predicción de consumo mediante **Naive Bayes** y atención automatizada de pedidos y recordatorios a través de **WhatsApp Cloud API (Meta)**.

---

## 1. Objetivo del Proyecto

Optimizar y centralizar la operación comercial de **Alfa Gas** permitiendo:

- Administrar clientes, direcciones de entrega, catálogo de productos, precios vigentes y pedidos desde una interfaz de escritorio rápida y accesible.
- Anticipar cuándo se agotará el gas de cada cliente mediante un modelo de **aprendizaje automático (Naive Bayes híbrido)** entrenado con el historial real de compras y respuestas a recordatorios.
- Automatizar la toma de pedidos, el registro de clientes nuevos y el envío de recordatorios de recarga por **WhatsApp**, sincronizando los eventos en tiempo real con la base de datos y la interfaz administrativa.
- Facilitar la toma de decisiones comerciales mediante reportes de ventas filtrables por zona geográfica y exportación a CSV, así como respaldos directos de la base de datos.

---

## 2. ¿Qué Puede Hacer el Sistema? (Funcionalidades)

### Control de acceso y seguridad
- Inicio de sesión sensible a mayúsculas/minúsculas (`BINARY`) con contraseñas encriptadas mediante **`bcrypt`**.
- **Roles diferenciados:**
  - **Administrador General:** acceso a todas las sucursales y gestión completa de cuentas administrativas.
  - **Administrador de Sucursal:** operación acotada a su sucursal asignada.

### Módulos principales
- **Clientes (`views/clientes_view.py`):** alta, edición, control de estado (`ACTIVO`, `PENDIENTE_REGISTRO`, `INACTIVO`, `BAJA`), gestión de dirección recurrente y filtros geográficos en cascada bidireccional (**Estado ↔ Municipio ↔ Colonia ↔ Calle**).
- **Pedidos (`views/pedidos_view.py`):** registro manual de pedidos con folio atómico único (`PED-XXXX`), visualización en tiempo real de pedidos recibidos por WhatsApp, cambio de estatus (`REGISTRADO`, `ENTREGADO`, `CANCELADO`, `FALLIDO`) y cálculo automático de subtotales/totales mediante triggers SQL.
- **Alertas y Predicciones (`views/alertas_view.py`):** cálculo de fecha estimada de agotamiento, cantidad sugerida y probabilidad de recompra usando **Naive Bayes** (`services/prediccion_service.py`), con envío de recordatorios por WhatsApp (mensajes interactivos con botones o plantillas aprobadas de Meta).
- **Bot Interactivo de WhatsApp (`services/webhook_whatsapp.py`):** atiende clientes automáticamente por WhatsApp para registrarse, consultar precios vigentes, revisar sus últimos pedidos, actualizar su domicilio, levantar nuevos pedidos (por litros, monto en pesos o piezas) y aceptar recargas rápidas desde recordatorios.
- **Historial (`views/historial_view.py`):** consulta del histórico completo de pedidos con búsqueda por folio/cliente, filtro por estatus y selector visual de rango de fechas.
- **Reportes por Zona (`views/reportes_view.py`):** resumen y desglose de ventas entregadas por Estado, Municipio, Colonia, Calle y rango de fechas, con exportación directa a archivos **CSV**.
- **Productos y Precios (`views/productos_view.py`):** administración de **Gas LP Estacionario** (por litro) y **Cilindros Portátiles** (10, 20, 30 y 45 kg por pieza), con historial de precios, fechas de vigencia y triggers MySQL que evitan traslapes de precios activos.
- **Ajustes y Administradores (`views/ajustes_view.py`, `views/administradores_view.py`):**
  - Configuración y prueba de conexión con **WhatsApp Cloud API**.
  - Cambio de contraseña y administración de usuarios (solo Administrador General).
  - Respaldo manual de la base de datos en formato `.sql` usando `mysqldump` / `mariadb-dump`.
  - Ajuste persistente del tamaño de fuente e íconos (`Pequeña`, `Normal`, `Mediana`, `Grande`) aplicado a vistas, tablas y modales sin parpadeo.

---

## 3. ¿Cómo Funciona? (Arquitectura y Flujo)

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                    AlfaGasApp (main.py - CustomTkinter)                 │
│  • Carga diferida (lazy loading) de vistas para arranque instantáneo    │
│  • Pool de conexiones MySQL (use_pure=True) vía core/database.py        │
│  • Escala tipográfica e íconos vectoriales HD (ui/config_ui.py, iconos) │
└───────────────────┬─────────────────────────────────┬───────────────────┘
                    │                                 │ callbacks en vivo
                    ▼                                 │
┌───────────────────────────────────────┐  ┌──────────┴───────────────────┐
│      Base de Datos MySQL/MariaDB      │◄─┤  Webhook Flask (puerto 5000) │
│           `faair_alfa_gas`            │  │  services/webhook_whatsapp.py│
│  • Tablas, vistas SQL y triggers      │  │  • Máquina de estados del Bot│
│  • Configurada en config/db_config.json  │  • Conecta con Meta Graph API│
└───────────────────▲───────────────────┘  └──────────▲───────────────────┘
                    │                                 │
                    └─────────────┬───────────────────┘
                                  ▼
                ┌───────────────────────────────────┐
                │ Motor Naive Bayes (Python puro)   │
                │  services/prediccion_service.py   │
                │  • Gaussiano (ciclo, regularidad, │
                │    volumen) + Categórico (Laplace)│
                └───────────────────────────────────┘
```

### Flujo operativo principal
1. **Arranque (`main.py`):** lee las preferencias visuales (`config/ui_config.json`), la conexión a MySQL (`config/db_config.json`) y levanta el servidor **Flask** del webhook en un hilo en segundo plano (puerto `5000`).
2. **Operación y sincronización en tiempo real:** cuando un cliente escribe por WhatsApp o acepta un recordatorio, el webhook registra el pedido/cambio en MySQL, actualiza las predicciones y dispara un callback seguro al hilo principal de Tkinter para refrescar automáticamente las pantallas abiertas (`pedidos`, `alertas`, `clientes`).
3. **Motor predictivo Naive Bayes:** combina variables continuas (`ratio_ciclo`, `regularidad`, `volumen_pedidos`) con variables categóricas (`respuesta_recordatorio`, `tasa_cumplimiento`, `origen_frecuente`) y suavizado de Laplace para calcular la probabilidad de recompra y la fecha estimada de agotamiento de cada cliente.
4. **Integridad en base de datos:** los triggers de `detalle_pedido` y `precio_producto` calculan automáticamente subtotales/totales de pedidos e impiden rangos de precios traslapados; las vistas (`vw_clientes_detalle`, `vw_pedidos_detalle`, `vw_alertas_prediccion`, `vw_productos_precios`, `vw_reportes_zona`) simplifican y aceleran las consultas.

---

## 4. Organización del Proyecto

```text
alfa-Gas-FAAIR/
├── main.py                         # Punto de entrada principal y gestor de vistas (lazy loading)
├── AlfaGas.spec                    # Configuración de PyInstaller para compilar AlfaGas.exe
├── README.md                       # Documentación general, credenciales, ejecución y host de BD
├── dist/
│   ├── AlfaGas.exe                 # Ejecutable independiente para Windows
│   ├── config/
│   │   ├── db_config.json          # Parámetros de conexión MySQL/MariaDB del ejecutable
│   │   └── whatsapp_config.json    # Credenciales y parámetros de WhatsApp Cloud API
│   └── respaldos_bd/               # Respaldos .sql generados desde el ejecutable
├── core/                           # Núcleo de negocio, conexión a BD y validaciones
│   ├── database.py                 # Pool MySQL, autenticación bcrypt, CRUD y respaldos mysqldump
│   ├── paths.py                    # Rutas centralizadas (compatible con código fuente y .exe)
│   ├── validaciones.py             # Validadores de formatos, tipos de dato y límites de negocio
│   └── excepciones.py              # Excepciones personalizadas (BD, validación, auth, WhatsApp)
├── services/                       # Servicios externos e inteligencia predictiva
│   ├── prediccion_service.py       # Clasificador Naive Bayes híbrido y actualización de predicciones
│   ├── whatsapp_service.py         # Cliente POO para WhatsApp Cloud API (texto, botones, listas, plantillas)
│   └── webhook_whatsapp.py         # Servidor Flask (/webhook) y máquina de estados del Bot
├── ui/                             # Componentes gráficos y utilidades de interfaz
│   ├── config_ui.py                # Escalado global de fuentes e íconos sin parpadeo (Windows)
│   ├── iconos.py                   # Motor de íconos vectoriales anti-aliased y caché de logo
│   ├── filtros_zona.py             # Controlador reutilizable de filtros geográficos en cascada
│   └── widgets.py                  # ComboBuscable, SelectorFecha, TooltipTabla y centrado de modales
├── views/                          # Pantallas de la aplicación (CustomTkinter)
│   ├── login_view.py               # Inicio de sesión
│   ├── menu_view.py                # Menú principal con acceso a los módulos
│   ├── clientes_view.py            # Gestión de clientes y domicilios
│   ├── pedidos_view.py             # Gestión de pedidos activos y registro manual
│   ├── alertas_view.py             # Predicciones Naive Bayes y envío de recordatorios WhatsApp
│   ├── historial_view.py           # Histórico de pedidos con filtros
│   ├── reportes_view.py            # Reportes de ventas por zona y exportación CSV
│   ├── productos_view.py           # Catálogo de productos y vigencia de precios
│   ├── ajustes_view.py             # Configuración de WhatsApp, seguridad, respaldos y fuente
│   └── administradores_view.py     # Administración de usuarios (solo Administrador General)
├── sql/                            # Scripts de base de datos
│   ├── faair_alfagas.sql           # Volcado completo (tablas, triggers, vistas y datos iniciales)
│   └── migracion_precios_activo.sql# Migración para columna `activo` y triggers de precios
├── assets/                         # Recursos gráficos
│   ├── alfaGasIcono.png            # Logo institucional
│   └── alfaGasIcono.ico            # Ícono de Windows del ejecutable y ventana
├── config/                         # Archivos de configuración en desarrollo (ui/whatsapp/db)
├── docs/                           # Páginas estáticas de privacidad y eliminación de datos (Meta)
├── respaldos_bd/                   # Respaldos locales de la base de datos
└── tablas csv/                     # Reportes CSV exportados
```

---

## 5. Credenciales del Sistema

> **Importante:** El inicio de sesión distingue **mayúsculas y minúsculas** en el nombre de usuario (`BINARY`).

### Administradores registrados

| Rol | Nombre completo | Usuario (`sql/faair_alfagas.sql`) | Contraseña | Sucursal asignada | Correo | Teléfono |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Administrador General** | Administrador General | `admin` | `12369` | Todas las sucursales (`NULL`) | `admin@alfagas.com` | `4491234567` |
| **Administrador de Sucursal** | Jay Buenrostro | `JayB.` *(o `jay` si usas la BD local ya modificada)* | `12369` | `1` — Sucursal Matriz Aguascalientes | `jaySocks@gmail.com` | `4491516705` |

> **Permisos por rol:**
> - **`admin` (Administrador General):** acceso completo a todas las sucursales y a la sección **Gestionar administradores / Nuevo administrador** en **Ajustes**.
> - **`JayB.` / `jay` (Administrador de Sucursal):** opera exclusivamente sobre la sucursal asignada (`Sucursal Matriz Aguascalientes`).

### Credenciales por defecto de la Base de Datos (XAMPP local)

| Parámetro | Valor por defecto |
| :--- | :--- |
| **Host** | `localhost` |
| **Puerto** | `3306` |
| **Base de datos** | `faair_alfa_gas` |
| **Usuario MySQL** | `root` |
| **Contraseña MySQL** | *(vacía)* `""` |

---

## 6. Cómo Ejecutar el Sistema

### Opción A: Usar el ejecutable `AlfaGas.exe` (sin instalar Python)

1. Asegúrate de que el servidor **MySQL / MariaDB** esté encendido (por ejemplo, inicia **MySQL** en **XAMPP Control Panel** si es local, o configura tu servidor remoto como se explica en la [Sección 7](#7-cómo-hacer-el-host-de-la-base-de-datos)).
2. Ubica el ejecutable en:
   ```text
   dist\AlfaGas.exe
   ```
3. Haz **doble clic** en `AlfaGas.exe` para abrir el sistema.
   - Al ejecutarse, crea o lee automáticamente (junto al `.exe`) las carpetas:
     - `config\` — guarda `db_config.json` (conexión a la BD), `ui_config.json` (tamaño de fuente) y `whatsapp_config.json` (API de WhatsApp).
     - `respaldos_bd\` — guarda los respaldos `.sql` generados desde **Ajustes → Guardar respaldo**.
   - Si Windows Defender SmartScreen muestra una advertencia de "editor desconocido", haz clic en **Más información → Ejecutar de todas formas**.
4. Inicia sesión con cualquiera de las credenciales de la [Sección 5](#5-credenciales-del-sistema).

> **Para llevar el sistema a otra PC:** copia `dist\AlfaGas.exe` a cualquier carpeta o USB. Si te conectarás a una base de datos en otro equipo o en la nube, copia o edita `config\db_config.json` en la misma carpeta que `AlfaGas.exe`.

### Opción B: Ejecutar desde código fuente (Python 3.11)

1. Instala las dependencias necesarias:
   ```powershell
   py -3.11 -m pip install customtkinter pillow mysql-connector-python bcrypt flask requests
   ```
2. Ejecuta la aplicación:
   ```powershell
   py -3.11 main.py
   ```

### Opción C: Recompilar el ejecutable

Si realizas cambios en el código fuente y quieres generar un nuevo `dist\AlfaGas.exe`:

```powershell
py -3.11 -m PyInstaller --clean --noconfirm AlfaGas.spec
```

---

## 7. Cómo Hacer el Host de la Base de Datos

El sistema se conecta a MySQL/MariaDB leyendo **`config/db_config.json`** ubicado en la misma carpeta que `AlfaGas.exe` (o en la raíz del proyecto si se corre con Python):

```json
{
  "host": "localhost",
  "port": 3306,
  "database": "faair_alfa_gas",
  "user": "root",
  "password": ""
}
```

> También se pueden sobrescribir estos valores mediante variables de entorno: `ALFAGAS_DB_HOST`, `ALFAGAS_DB_PORT`, `ALFAGAS_DB_NAME`, `ALFAGAS_DB_USER` y `ALFAGAS_DB_PASSWORD`.

---

### Escenario 1: Host Local en la misma PC (XAMPP — recomendado para pruebas)

1. Instala e inicia **XAMPP** (`C:\xampp\xampp-control.exe`).
2. Presiona **Start** en **Apache** (solo para usar phpMyAdmin) y **MySQL**.
3. Abre en tu navegador: `http://localhost/phpmyadmin`
4. Crea la base de datos:
   - Haz clic en **Nueva** (panel izquierdo).
   - Nombre: **`faair_alfa_gas`**
   - Cotejamiento: **`utf8mb4_unicode_ci`**
   - Haz clic en **Crear**.
5. Importa la estructura y datos iniciales:
   - Selecciona la base de datos **`faair_alfa_gas`**.
   - Ve a la pestaña **Importar**.
   - Selecciona el archivo `sql\faair_alfagas.sql`.
   - Haz clic en **Importar** (al final de la página).
6. Deja `config/db_config.json` con los valores por defecto (`localhost`, puerto `3306`, usuario `root`, contraseña `""`) y abre `AlfaGas.exe`.

---

### Escenario 2: Host en Red Local / LAN (1 PC servidor y varias PCs cliente)

Ideal cuando varias computadoras de la misma oficina o sucursal comparten la base de datos.

#### En la PC Servidor (donde está XAMPP):

1. Sigue los pasos del **Escenario 1** para tener `faair_alfa_gas` importada en XAMPP.
2. **Habilita conexiones externas en MariaDB/MySQL:**
   - Abre `C:\xampp\mysql\bin\my.ini`.
   - Si existe `bind-address=127.0.0.1`, cámbiala a `bind-address=0.0.0.0` (o coméntala con `#`).
   - Reinicia **MySQL** en XAMPP Control Panel.
3. **Crea un usuario MySQL con acceso remoto** (en phpMyAdmin → pestaña **SQL**):
   ```sql
   CREATE USER 'alfagas_app'@'%' IDENTIFIED BY 'TuClaveSegura2026';
   GRANT ALL PRIVILEGES ON faair_alfa_gas.* TO 'alfagas_app'@'%';
   FLUSH PRIVILEGES;
   ```
4. **Abre el puerto `3306` en el Firewall de Windows** (PowerShell como Administrador):
   ```powershell
   New-NetFirewallRule -DisplayName "MySQL Alfa Gas (3306)" -Direction Inbound -Protocol TCP -LocalPort 3306 -Action Allow
   ```
5. **Obtén la IP local de la PC Servidor:**
   ```powershell
   ipconfig
   ```
   Anota la **Dirección IPv4** (por ejemplo, `192.168.1.50`).

#### En cada PC Cliente (donde corre `AlfaGas.exe`):

1. Edita (o crea) `config\db_config.json` junto a `AlfaGas.exe`:
   ```json
   {
     "host": "192.168.1.50",
     "port": 3306,
     "database": "faair_alfa_gas",
     "user": "alfagas_app",
     "password": "TuClaveSegura2026"
   }
   ```
2. Ejecuta `AlfaGas.exe`.

---

### Escenario 3: Host en la Nube (Acceso por Internet)

Puedes alojar MySQL/MariaDB en servicios administrados como **Railway**, **Aiven**, **AlwaysData**, **Clever Cloud** o un **VPS** (Ubuntu/Debian con MariaDB).

1. **Crea la instancia MySQL / MariaDB** en tu proveedor y anota `Host`, `Port`, `Database`, `User` y `Password`.
2. **Prepara el archivo SQL para servidores administrados** *(importante)*:
   El archivo `sql\faair_alfagas.sql` incluye vistas con ``DEFINER=`root`@`localhost` ``, lo cual suele rechazarse en la nube si tu usuario no es `root`. Genera una copia limpia en PowerShell:
   ```powershell
   (Get-Content sql\faair_alfagas.sql -Raw) -replace 'DEFINER=`root`@`localhost` SQL SECURITY DEFINER ', '' | Set-Content sql\faair_alfagas_cloud.sql -Encoding UTF8
   ```
3. **Importa `sql\faair_alfagas_cloud.sql`** con **MySQL Workbench**, **DBeaver**, **HeidiSQL**, **phpMyAdmin** o desde consola:
   ```powershell
   mysql -h TU_HOST -P TU_PUERTO -u TU_USUARIO -p TU_BASE_DE_DATOS < sql\faair_alfagas_cloud.sql
   ```
4. **Actualiza `config\db_config.json`** junto a `AlfaGas.exe` con los datos del proveedor:
   ```json
   {
     "host": "TU_HOST_EN_LA_NUBE",
     "port": 3306,
     "database": "TU_BASE_DE_DATOS",
     "user": "TU_USUARIO",
     "password": "TU_PASSWORD"
   }
   ```
5. Ejecuta `AlfaGas.exe`.

---

## 8. Notas Adicionales (WhatsApp, Respaldos y Solución de Problemas)

- **Webhook de WhatsApp:** al iniciar `AlfaGas.exe`, el servidor Flask queda escuchando en `http://localhost:5000/webhook`. Para conectarlo con Meta WhatsApp Cloud API, configura tus credenciales en **Ajustes → Conexión con WhatsApp → Configurar API** (o en `config/whatsapp_config.json`) y expón el puerto `5000` mediante un túnel HTTPS (como `ngrok http 5000` o Cloudflare Tunnel).
- **Respaldos manuales:** desde **Ajustes → Base de datos local → Guardar respaldo**, el sistema detecta automáticamente `C:\xampp\mysql\bin\mysqldump.exe` y otras rutas estándar de MySQL/MariaDB en Windows y Linux.
- **Solución rápida de problemas:**
  - *Error: "No se pudo conectar a la base de datos"* → Verifica que MySQL esté iniciado y que `host`, `port`, `database`, `user` y `password` en `config\db_config.json` coincidan con tu servidor.
  - *Error de inicio de sesión* → Respeta mayúsculas y minúsculas del usuario (`admin` o `JayB.` / `jay`) y verifica que la contraseña sea `12369`.
