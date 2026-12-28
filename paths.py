"""Resolve os diretórios do app, funcione ele como script ou como .exe.

Quando o app roda via `python app.py`, os dados ficam na própria pasta do
projeto. Quando roda empacotado pelo PyInstaller (sys.frozen), `__file__`
aponta para uma pasta temporária interna do bundle, que some ao fechar. Por
isso, nesse caso, gravamos os dados ao LADO do executável (na pasta onde o
.exe está), para que anotações, logs e a chave persistam entre execuções.

Estrutura dos dados (na base_dir):
    config.json          # chave do Gemini, modelo, pasta de backup escolhida
    app-state.json       # id do último diário aberto
    diarios/
        <id>/            # um diretório por diário
            meta.json    # nome de exibição, datas de criação/edição
            data/        # entradas, um JSON por mês (AAAA-MM.json)
            logs/        # log de diagnóstico das gerações
            relatorios/  # relatórios gerados, um .md por geração
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def base_dir() -> Path:
    """Pasta onde os arquivos de dados do usuário devem ficar.

    - Empacotado (.exe): a pasta onde o executável está.
    - Script normal: a pasta deste arquivo (raiz do projeto).
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


# Raiz de todos os diários.
DIARIES_DIR = base_dir() / "diarios"

# Estado e configuração do app.
CONFIG_FILE = base_dir() / "config.json"
STATE_FILE = base_dir() / "app-state.json"
ENV_FILE = base_dir() / ".env"


def default_backup_dir() -> Path:
    """Pasta de backup padrão, FORA da pasta do app.

    Em Documentos\\WorklogAI, para que os dados sobrevivam mesmo que o
    programa (o .exe) seja apagado/desinstalado.
    """
    home = Path(os.path.expanduser("~"))
    docs = home / "Documents"
    if not docs.exists():
        # Em alguns sistemas a pasta é "Documentos".
        alt = home / "Documentos"
        docs = alt if alt.exists() else docs
    return docs / "WorklogAI"


# Compatibilidade: alguns módulos antigos esperavam estes nomes. O diário
# ativo é resolvido dinamicamente em diaries.py; estes apontam para a raiz.
DATA_DIR = DIARIES_DIR
LOGS_DIR = DIARIES_DIR
