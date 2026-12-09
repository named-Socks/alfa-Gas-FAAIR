"""Rutas centralizadas del proyecto Alfa Gas."""

import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
CONFIG_DIR = os.path.join(ROOT_DIR, "config")
RESPALDOS_DIR = os.path.join(ROOT_DIR, "respaldos_bd")
SQL_DIR = os.path.join(ROOT_DIR, "sql")

LOGO_PATH = os.path.join(ASSETS_DIR, "alfaGasIcono.png")
UI_CONFIG_PATH = os.path.join(CONFIG_DIR, "ui_config.json")
WHATSAPP_CONFIG_PATH = os.path.join(CONFIG_DIR, "whatsapp_config.json")
