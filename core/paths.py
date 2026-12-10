"""Rutas centralizadas del proyecto Alfa Gas (compatible con desarrollo y ejecutable PyInstaller)."""

import os
import sys

if getattr(sys, "frozen", False):
    # Carpeta persistente donde vive AlfaGas.exe (configuración y respaldos)
    ROOT_DIR = os.path.dirname(os.path.abspath(sys.executable))
    # Carpeta interna temporal/empaquetada con recursos de solo lectura (assets)
    BUNDLE_DIR = getattr(sys, "_MEIPASS", ROOT_DIR)
else:
    ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    BUNDLE_DIR = ROOT_DIR

ASSETS_DIR = os.path.join(BUNDLE_DIR, "assets")
CONFIG_DIR = os.path.join(ROOT_DIR, "config")
RESPALDOS_DIR = os.path.join(ROOT_DIR, "respaldos_bd")
SQL_DIR = os.path.join(ROOT_DIR, "sql")

LOGO_PATH = os.path.join(ASSETS_DIR, "alfaGasIcono.png")
ICON_PATH = os.path.join(ASSETS_DIR, "alfaGasIcono.ico")
UI_CONFIG_PATH = os.path.join(CONFIG_DIR, "ui_config.json")
WHATSAPP_CONFIG_PATH = os.path.join(CONFIG_DIR, "whatsapp_config.json")
DB_CONFIG_PATH = os.path.join(CONFIG_DIR, "db_config.json")
