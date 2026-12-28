"""Carrega variáveis de ambiente de um arquivo .env na pasta do projeto.

Isso permite definir a GEMINI_API_KEY uma única vez (no arquivo .env) e
simplesmente executar o app, sem precisar digitar a chave toda vez.

Implementação em Python puro, sem dependências externas. Variáveis já
presentes no ambiente têm prioridade e NÃO são sobrescritas pelo .env.
"""

from __future__ import annotations

import os
from pathlib import Path

from paths import ENV_FILE

ENV_PATH = ENV_FILE


def load_env(path: Path = ENV_PATH) -> None:
    """Lê o arquivo .env (se existir) e popula os.environ.

    Formato aceito por linha: CHAVE=valor
    - Linhas em branco e começando com '#' são ignoradas.
    - Aspas simples ou duplas ao redor do valor são removidas.
    - Um prefixo opcional 'export ' é aceito e ignorado.
    """
    if not path.exists():
        return
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return

    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if (len(value) >= 2) and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value
