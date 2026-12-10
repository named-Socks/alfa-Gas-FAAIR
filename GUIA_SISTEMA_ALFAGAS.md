# Alfa Gas (FAAIR) — Guía de Ejecución, Credenciales y Host de Base de Datos

Esta guía explica cómo ejecutar el sistema de escritorio **Alfa Gas** (`AlfaGas.exe`), las credenciales de acceso de los administradores y cómo alojar (*hacer host*) la base de datos MySQL/MariaDB de forma local, en red local (LAN) o en la nube.

---

## 1. Credenciales del Sistema

> **Importante:** El inicio de sesión distingue **mayúsculas y minúsculas** en el nombre de usuario (`BINARY`).

### Administradores registrados

| Rol | Nombre completo | Usuario (`sql/faair_alfagas.sql`) | Contraseña | Sucursal asignada | Correo | Teléfono |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Administrador General** | Administrador General | `admin` | `12369` | Todas las sucursales (`NULL`) | `admin@alfagas.com` | `4491234567` |
| **Administrador de Sucursal** | Jay Buenrostro | `JayB.` *(o `jay` si usas la BD local ya modificada)* | `12369` | `1` — Sucursal Matriz Aguascalientes | `jaySocks@gmail.com` | `4491516705` |

> **Nota sobre los permisos:**
> - **`admin` (Administrador General):** Tiene acceso completo a todas las sucursales y al módulo **Gestionar administradores / Nuevo administrador** dentro de **Ajustes**.
> - **`JayB.` / `jay` (Administrador de Sucursal):** Opera exclusivamente sobre la sucursal asignada (`Sucursal Matriz Aguascalientes`).

### Credenciales por defecto de la Base de Datos (XAMPP local)

| Parámetro | Valor por defecto |
| :--- | :--- |
| **Host** | `localhost` |
| **Puerto** | `3306` |
| **Base de datos** | `faair_alfa_gas` |
| **Usuario MySQL** | `root` |
| **Contraseña MySQL** | *(vacía)* `""` |

---

## 2. Cómo Ejecutar el Sistema (`AlfaGas.exe`)

### Opción A: Usar el ejecutable (sin instalar Python)

1. Asegúrate de que el servidor de base de datos **MySQL / MariaDB** esté encendido (por ejemplo, inicia **MySQL** en **XAMPP Control Panel** si es local, o configura tu servidor remoto como se explica en la [Sección 3](#3-cómo-hacer-el-host-de-la-base-de-datos)).
2. Ubica el archivo ejecutable generado en:
   ```text
   dist\AlfaGas.exe
   ```
3. Haz **doble clic** en `AlfaGas.exe` para abrir el sistema.
   - La primera vez que se ejecuta, creará automáticamente (junto al `.exe`) las carpetas:
     - `config\` — guarda `db_config.json` (conexión a la BD), `ui_config.json` (tamaño de fuente) y `whatsapp_config.json` (API de WhatsApp).
     - `respaldos_bd\` — guarda los respaldos `.sql` generados desde **Ajustes → Guardar respaldo**.
   - Si Windows Defender SmartScreen muestra una advertencia de "editor desconocido", haz clic en **Más información → Ejecutar de todas formas**.
4. Inicia sesión con cualquiera de las credenciales de la [Sección 1](#1-credenciales-del-sistema).

> **Tip para distribuir el ejecutable a otra computadora:**
> Puedes copiar `dist\AlfaGas.exe` a cualquier carpeta o USB. Si te conectarás a una base de datos en otro equipo o en la nube, copia o edita el archivo `config\db_config.json` en la misma carpeta donde pongas `AlfaGas.exe`.

### Opción B: Recompilar el ejecutable desde el código fuente

Si haces cambios al código Python y necesitas generar un nuevo `AlfaGas.exe`:

```powershell
py -3.11 -m PyInstaller --clean --noconfirm AlfaGas.spec
```

El nuevo ejecutable se generará en `dist\AlfaGas.exe`.

---

## 3. Cómo Hacer el Host de la Base de Datos

El sistema se conecta a MySQL/MariaDB leyendo el archivo **`config/db_config.json`** ubicado en la misma carpeta que `AlfaGas.exe` (o en la raíz del proyecto si se corre con Python):

```json
{
  "host": "localhost",
  "port": 3306,
  "database": "faair_alfa_gas",
  "user": "root",
  "password": ""
}
```

> También puedes sobrescribir estos valores con variables de entorno del sistema: `ALFAGAS_DB_HOST`, `ALFAGAS_DB_PORT`, `ALFAGAS_DB_NAME`, `ALFAGAS_DB_USER` y `ALFAGAS_DB_PASSWORD`.

Elige el escenario que necesites:

---

### Escenario 1: Host Local en la misma PC (XAMPP — el más rápido)

1. Instala e inicia **XAMPP** (`C:\xampp\xampp-control.exe`).
2. Presiona **Start** en **Apache** (solo necesario para phpMyAdmin) y **MySQL**.
3. Abre en tu navegador: `http://localhost/phpmyadmin`
4. Crea la base de datos:
   - Haz clic en **Nueva** (panel izquierdo).
   - Nombre de la base de datos: **`faair_alfa_gas`**
   - Cotejamiento: **`utf8mb4_unicode_ci`**
   - Haz clic en **Crear**.
5. Importa la estructura y datos iniciales:
   - Selecciona la base de datos **`faair_alfa_gas`**.
   - Ve a la pestaña **Importar**.
   - Selecciona el archivo `sql\faair_alfagas.sql`.
   - Haz clic en **Importar** (al final de la página).
6. Deja `config/db_config.json` con los valores por defecto (`localhost`, puerto `3306`, usuario `root`, contraseña `""`) y ejecuta `AlfaGas.exe`.

---

### Escenario 2: Host en Red Local / LAN (1 PC como servidor y otras PCs conectándose)

Ideal si varias computadoras de la oficina/sucursal usarán `AlfaGas.exe` compartiendo la misma base de datos.

#### En la PC Servidor (donde está XAMPP):

1. Sigue los pasos del **Escenario 1** para tener `faair_alfa_gas` cargada en XAMPP.
2. **Habilita conexiones externas en MariaDB/MySQL:**
   - Abre `C:\xampp\mysql\bin\my.ini`.
   - Si existe la línea `bind-address=127.0.0.1`, cámbiala a `bind-address=0.0.0.0` (o coméntala con `#`).
   - Reinicia **MySQL** en XAMPP Control Panel.
3. **Crea un usuario MySQL con acceso remoto** (abre phpMyAdmin → pestaña **SQL** y ejecuta):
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
   Anota la **Dirección IPv4** (ejemplo: `192.168.1.50`).

#### En cada PC Cliente (donde corre `AlfaGas.exe`):

1. Abre (o crea) `config\db_config.json` junto a `AlfaGas.exe` y coloca la IP del servidor:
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

### Escenario 3: Host en la Nube (Acceso desde cualquier lugar por Internet)

Puedes alojar MySQL/MariaDB en un servicio administrado como **Railway**, **Aiven**, **AlwaysData**, **Clever Cloud** o un **VPS** (Ubuntu/Debian con MariaDB).

1. **Crea una instancia MySQL / MariaDB** en tu proveedor y obtén tus datos de conexión:
   - `Host` (ej. `mysql-xxxx.aivencloud.com` o `monorail.proxy.rlwy.net`)
   - `Port` (ej. `3306` o el puerto asignado por el proveedor)
   - `Database` (ej. `faair_alfa_gas` o el nombre asignado por el proveedor)
   - `User` y `Password`
2. **Prepara el archivo SQL para servidores en la nube** *(muy importante)*:
   El archivo `sql\faair_alfagas.sql` incluye vistas con ``DEFINER=`root`@`localhost` ``, lo cual suele ser rechazado en servidores administrados donde tu usuario no es `root`.
   Antes de importar, genera una copia limpia ejecutando en PowerShell:
   ```powershell
   (Get-Content sql\faair_alfagas.sql -Raw) -replace 'DEFINER=`root`@`localhost` SQL SECURITY DEFINER ', '' | Set-Content sql\faair_alfagas_cloud.sql -Encoding UTF8
   ```
3. **Importa `sql\faair_alfagas_cloud.sql`** usando **MySQL Workbench**, **DBeaver**, **HeidiSQL**, **phpMyAdmin** o desde consola:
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

## 4. Notas Adicionales (WhatsApp y Respaldos)

- **Webhook de WhatsApp:** Al abrir `AlfaGas.exe`, el sistema inicia automáticamente el servidor webhook local en el puerto **`5000`** (`http://localhost:5000/webhook`). Para conectarlo con Meta WhatsApp Cloud API, configura tus credenciales en **Ajustes → Conexión con WhatsApp → Configurar API** (o edita `config/whatsapp_config.json`) y expón el puerto `5000` mediante un túnel HTTPS (por ejemplo, `ngrok http 5000` o Cloudflare Tunnel).
- **Respaldos manuales:** Desde **Ajustes → Base de datos local → Guardar respaldo**, el sistema usa `mysqldump` / `mariadb-dump` (detecta automáticamente `C:\xampp\mysql\bin\mysqldump.exe` y rutas estándar de MySQL/MariaDB).
- **Solución rápida de problemas:**
  - *Error: "No se pudo conectar a la base de datos"* → Verifica que MySQL esté iniciado y que `host`, `port`, `database`, `user` y `password` en `config\db_config.json` sean correctos.
  - *Error de inicio de sesión* → Verifica mayúsculas/minúsculas del usuario (`admin` o `JayB.` / `jay`) y que la contraseña sea `12369`.
