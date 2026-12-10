# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("assets/alfaGasIcono.png", "assets"),
    ("assets/alfaGasIcono.ico", "assets"),
]
datas += collect_data_files("customtkinter")
datas += collect_data_files("certifi")

hiddenimports = [
    # Vistas cargadas con importlib.import_module en main.py
    "views.login_view",
    "views.menu_view",
    "views.clientes_view",
    "views.alertas_view",
    "views.pedidos_view",
    "views.historial_view",
    "views.reportes_view",
    "views.productos_view",
    "views.ajustes_view",
    "views.administradores_view",
    # Módulos dinámicos de Pillow / MySQL / bcrypt
    "PIL._tkinter_finder",
    "bcrypt",
    "mysql.connector.locales.eng.client_error",
]
hiddenimports += collect_submodules("mysql.connector.locales")
hiddenimports += collect_submodules("mysql.connector.plugins")

excludes = [
    "matplotlib",
    "numpy",
    "pandas",
    "scipy",
    "cv2",
    "selenium",
    "streamlit",
    "pyarrow",
    "sympy",
    "altair",
    "pydeck",
    "moviepy",
    "imageio",
    "faker",
    "openpyxl",
    "pytube",
    "uvicorn",
    "starlette",
    "watchdog",
    "pytest",
    "IPython",
    "jupyter",
    "notebook",
]

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AlfaGas",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/alfaGasIcono.ico",
)
