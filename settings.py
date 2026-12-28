"""Configuração da chave do Gemini e do modelo, com persistência em config.json.

A chave pode vir de três lugares, nesta ordem de prioridade:
    1. Variável de ambiente (GEMINI_API_KEY / GEMINI_MODEL)
    2. Arquivo config.json ao lado do app/executável
    3. Arquivo .env

A interface web grava a chave da pessoa no config.json. Assim, quem usa o
executável só precisa colar a própria chave uma vez, por uma tela, sem mexer
em arquivos de texto nem em variáveis de ambiente.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from paths import CONFIG_FILE

# Modelo padrão. Pode ser trocado pela pessoa na tela de Configuração, sem
# mexer no código — útil quando o Google aposenta uma versão específica.
DEFAULT_MODEL = "gemini-3.5-flash"


def _read_config_file() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def get_api_key() -> str:
    """Retorna a chave efetiva (ambiente > config.json > .env), ou string vazia."""
    env = os.environ.get("GEMINI_API_KEY", "").strip()
    if env:
        return env
    cfg = _read_config_file().get("api_key", "")
    return cfg.strip() if isinstance(cfg, str) else ""


def get_model() -> str:
    """Retorna o modelo efetivo (ambiente > config.json > padrão)."""
    env = os.environ.get("GEMINI_MODEL", "").strip()
    if env:
        return env
    cfg = _read_config_file().get("model", "")
    if isinstance(cfg, str) and cfg.strip():
        return cfg.strip()
    return DEFAULT_MODEL


def get_backup_dir() -> str:
    """Pasta de backup escolhida pela pessoa (vazio = usar o padrão)."""
    cfg = _read_config_file().get("backup_dir", "")
    return cfg.strip() if isinstance(cfg, str) else ""


def has_api_key() -> bool:
    return bool(get_api_key())


def key_source() -> str:
    """De onde a chave está vindo, para exibir na interface."""
    if os.environ.get("GEMINI_API_KEY", "").strip():
        return "variável de ambiente"
    cfg = _read_config_file().get("api_key", "")
    if isinstance(cfg, str) and cfg.strip():
        return "config.json"
    return "nenhuma"


def save_config(
    api_key: str | None = None,
    model: str | None = None,
    backup_dir: str | None = None,
) -> None:
    """Grava chave, modelo e/ou pasta de backup no config.json (atômico)."""
    cfg = _read_config_file()
    if api_key is not None:
        cfg["api_key"] = api_key.strip()
    if model is not None:
        cfg["model"] = model.strip()
    if backup_dir is not None:
        cfg["backup_dir"] = backup_dir.strip()

    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, CONFIG_FILE)
