"""Caminhos e constantes globais.

Funciona tanto rodando do código-fonte quanto dentro do EXE gerado pelo PyInstaller
(modo onedir). Nunca use sys.executable como comando de subprocesso no EXE
(ele aponta para o próprio programa e causaria múltiplas aberturas).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Shark3"  # nome provisório: troque aqui, em build.spec e em installer.iss
APP_VERSION = "1.1.0"

FROZEN = bool(getattr(sys, "frozen", False))

if FROZEN:
    BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))  # pasta _internal
    EXE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
    EXE_DIR = BASE_DIR

ASSETS_DIR = BASE_DIR / "assets"
BIN_DIRS = [EXE_DIR / "bin", BASE_DIR / "bin"]  # deno.exe / ffmpeg.exe opcionais

def _writable(path: Path) -> bool:
    """True se o diretório existe (ou pode ser criado) e aceita escrita."""
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / f".write_test_{os.getpid()}"
        probe.write_bytes(b"")
        probe.unlink()
        return True
    except OSError:
        return False


# Dados do Shark3 (config, EQ, biblioteca, logs e cache).
# - versão instalada (EXE): tenta {pasta do Shark3}\data; se não houver permissão
#   (ex.: instalado em Program Files), cai para %LOCALAPPDATA%\Shark3;
# - rodando do código-fonte: fica em ~/.shark3, sem misturar com a instalação.
if FROZEN:
    _preferred = EXE_DIR / "data"
    _fallback = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / APP_NAME
    if _writable(_preferred):
        DATA_DIR = _preferred
    elif _writable(_fallback):
        DATA_DIR = _fallback
    else:
        DATA_DIR = Path.home() / ".shark3"
else:
    DATA_DIR = Path.home() / ".shark3"
CONFIG_PATH = DATA_DIR / "config.json"
DB_PATH = DATA_DIR / "library.db"
LOG_PATH = DATA_DIR / "app.log"
UI_DIR = DATA_DIR / "ui"
TMP_DIR = DATA_DIR / "tmp"
