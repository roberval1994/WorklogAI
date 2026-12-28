"""Gerenciamento de múltiplos diários.

Cada diário é uma pasta em diarios/<id>/ com seu próprio data/, logs/ e
relatorios/. Isso mantém cada atividade (trabalho, graduação, pós, projetos)
totalmente isolada: trocar de diário nunca mistura ou perde dados de outro.

O "diário ativo" é guardado em app-state.json. Ao abrir, o app entra no
último diário editado. Se nenhum existir ainda, um diário padrão é criado.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import unicodedata
import uuid
from datetime import datetime
from pathlib import Path

from paths import DIARIES_DIR, STATE_FILE

# Diário ativo em memória (id). Resolvido na primeira necessidade.
_active_id: str | None = None


# ---------------------------------------------------------------------------
# Utilidades de id/slug
# ---------------------------------------------------------------------------
def _slugify(name: str) -> str:
    """Gera um id de pasta seguro a partir do nome de exibição."""
    norm = unicodedata.normalize("NFKD", name)
    norm = norm.encode("ascii", "ignore").decode("ascii")
    norm = norm.lower().strip()
    norm = re.sub(r"[^a-z0-9]+", "-", norm).strip("-")
    return norm or "diario"


def _unique_id(base: str) -> str:
    """Garante um id de pasta único dentro de diarios/."""
    candidate = base
    i = 2
    while (DIARIES_DIR / candidate).exists():
        candidate = f"{base}-{i}"
        i += 1
    return candidate


# ---------------------------------------------------------------------------
# Estado (último diário aberto)
# ---------------------------------------------------------------------------
def _read_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _write_state(active_id: str) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps({"active": active_id}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(tmp, STATE_FILE)


# ---------------------------------------------------------------------------
# meta.json de cada diário
# ---------------------------------------------------------------------------
def _meta_path(diary_id: str) -> Path:
    return DIARIES_DIR / diary_id / "meta.json"


def _read_meta(diary_id: str) -> dict:
    path = _meta_path(diary_id)
    if not path.exists():
        return {"id": diary_id, "name": diary_id}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("id", diary_id)
            data.setdefault("name", diary_id)
            return data
    except (json.JSONDecodeError, OSError):
        pass
    return {"id": diary_id, "name": diary_id}


def _write_meta(diary_id: str, meta: dict) -> None:
    path = _meta_path(diary_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _touch(diary_id: str) -> None:
    """Atualiza o 'última edição' do diário (usado para ordenar/abrir)."""
    meta = _read_meta(diary_id)
    meta["updated_at"] = datetime.now().isoformat(timespec="seconds")
    _write_meta(diary_id, meta)


# ---------------------------------------------------------------------------
# Operações de diário
# ---------------------------------------------------------------------------
def _valid_ids() -> list[str]:
    if not DIARIES_DIR.exists():
        return []
    return [p.name for p in DIARIES_DIR.iterdir() if p.is_dir()]


def create_diary(name: str) -> dict:
    """Cria um novo diário com o nome de exibição informado."""
    name = (name or "").strip()
    if not name:
        raise ValueError("O nome do diário não pode ser vazio.")
    diary_id = _unique_id(_slugify(name))
    now = datetime.now().isoformat(timespec="seconds")
    root = DIARIES_DIR / diary_id
    (root / "data").mkdir(parents=True, exist_ok=True)
    (root / "logs").mkdir(parents=True, exist_ok=True)
    (root / "relatorios").mkdir(parents=True, exist_ok=True)
    _write_meta(diary_id, {
        "id": diary_id,
        "name": name,
        "created_at": now,
        "updated_at": now,
    })
    return _read_meta(diary_id)


def ensure_initialized() -> str:
    """Garante que exista pelo menos um diário e retorna o id do ativo."""
    DIARIES_DIR.mkdir(parents=True, exist_ok=True)
    ids = _valid_ids()
    if not ids:
        meta = create_diary("Meu diário")
        _write_state(meta["id"])
        return meta["id"]

    state = _read_state()
    active = state.get("active")
    if active in ids:
        return active
    # Último editado como fallback.
    ids_sorted = sorted(
        ids, key=lambda d: _read_meta(d).get("updated_at", ""), reverse=True
    )
    chosen = ids_sorted[0]
    _write_state(chosen)
    return chosen


def active_id() -> str:
    global _active_id
    if _active_id is None:
        _active_id = ensure_initialized()
    return _active_id


def set_active(diary_id: str) -> dict:
    """Troca o diário ativo. Levanta ValueError se não existir."""
    global _active_id
    if diary_id not in _valid_ids():
        raise ValueError("Diário não encontrado.")
    _active_id = diary_id
    _write_state(diary_id)
    _touch(diary_id)
    return _read_meta(diary_id)


def list_diaries() -> list[dict]:
    """Lista os diários (mais recentemente editados primeiro)."""
    ensure_initialized()
    metas = [_read_meta(d) for d in _valid_ids()]
    metas.sort(key=lambda m: m.get("updated_at", ""), reverse=True)
    return metas


def _has_any_entry(diary_id: str) -> bool:
    data = DIARIES_DIR / diary_id / "data"
    if not data.is_dir():
        return False
    for p in data.glob("*.json"):
        try:
            import json
            if json.loads(p.read_text(encoding="utf-8")):
                return True
        except (OSError, ValueError):
            continue
    return False


def is_fresh() -> bool:
    """True se o app parece recém-iniciado: um único diário, sem entradas.

    Serve para decidir se vale oferecer o carregamento de um backup existente,
    sem incomodar quem já tem conteúdo.
    """
    ensure_initialized()
    ids = _valid_ids()
    if len(ids) != 1:
        return False
    return not _has_any_entry(ids[0])


def reload() -> str:
    """Esquece o diário ativo em cache e re-resolve (após importar diários)."""
    global _active_id
    _active_id = None
    return ensure_initialized()


def rename_diary(diary_id: str, new_name: str) -> dict:
    new_name = (new_name or "").strip()
    if not new_name:
        raise ValueError("O nome não pode ser vazio.")
    if diary_id not in _valid_ids():
        raise ValueError("Diário não encontrado.")
    meta = _read_meta(diary_id)
    meta["name"] = new_name
    meta["updated_at"] = datetime.now().isoformat(timespec="seconds")
    _write_meta(diary_id, meta)
    return meta


def delete_diary(diary_id: str) -> str:
    """Exclui um diário. Não permite apagar o último. Retorna o novo ativo."""
    global _active_id
    ids = _valid_ids()
    if diary_id not in ids:
        raise ValueError("Diário não encontrado.")
    if len(ids) == 1:
        raise ValueError("Não é possível excluir o único diário existente.")
    shutil.rmtree(DIARIES_DIR / diary_id, ignore_errors=True)
    _active_id = None
    return ensure_initialized()


# ---------------------------------------------------------------------------
# Caminhos do diário ATIVO (usados por storage.py / logger.py)
# ---------------------------------------------------------------------------
def data_dir() -> Path:
    d = DIARIES_DIR / active_id() / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d


def logs_dir() -> Path:
    d = DIARIES_DIR / active_id() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def reports_dir() -> Path:
    d = DIARIES_DIR / active_id() / "relatorios"
    d.mkdir(parents=True, exist_ok=True)
    return d


def touch_active() -> None:
    _touch(active_id())
