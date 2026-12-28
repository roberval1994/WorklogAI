"""Backup dos diários para um local FORA da pasta do programa.

Objetivo: se o WorklogAI (o .exe) for apagado ou desinstalado, as anotações,
logs e relatórios não se perdem. Por isso o backup vai, por padrão, para
Documentos\\WorklogAI\\backup — uma pasta que não some junto com o programa.

Duas formas de uso:
    1. Backup automático (auto_backup): após cada mudança relevante, uma cópia
       atualizada de todos os diários é espelhada na pasta de backup.
    2. Exportar/Importar .zip: a pessoa baixa um .zip com tudo e pode restaurar
       depois, em outra máquina ou após reinstalar.
"""

from __future__ import annotations

import io
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

import settings
from paths import DIARIES_DIR, default_backup_dir


def backup_root() -> Path:
    """Pasta onde o backup é gravado (configurável; padrão em Documentos)."""
    custom = settings.get_backup_dir()
    base = Path(custom) if custom else default_backup_dir()
    return base / "backup"


def auto_backup() -> Path | None:
    """Espelha todos os diários na pasta de backup. Silencioso em caso de erro.

    Mantém também uma cópia espelhada 'diarios/' sempre atualizada. Não
    interrompe o app se o backup falhar (ex.: pasta sem permissão).
    """
    try:
        dest = backup_root() / "diarios"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if DIARIES_DIR.exists():
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            shutil.copytree(DIARIES_DIR, dest)
        return dest
    except OSError:
        return None


def _is_diary_dir(path: Path) -> bool:
    """Uma pasta é um diário se tiver meta.json ou uma subpasta data/."""
    return path.is_dir() and ((path / "meta.json").exists() or (path / "data").is_dir())


def _find_diaries_root(folder: Path) -> Path | None:
    """Localiza, dentro de 'folder', a pasta que contém os diários.

    Aceita tanto uma pasta que JÁ é a raiz de diários (tem subpastas de diário
    diretamente), quanto uma que contém uma subpasta 'diarios/' (como no backup
    e no .zip). Retorna a raiz encontrada ou None.
    """
    if not folder.exists() or not folder.is_dir():
        return None
    # Caso 1: a própria pasta tem diários dentro.
    if any(_is_diary_dir(p) for p in folder.iterdir()):
        return folder
    # Caso 2: tem uma subpasta 'diarios/'.
    sub = folder / "diarios"
    if sub.is_dir() and any(_is_diary_dir(p) for p in sub.iterdir()):
        return sub
    # Caso 3: estrutura de backup (backup/diarios).
    sub2 = folder / "backup" / "diarios"
    if sub2.is_dir() and any(_is_diary_dir(p) for p in sub2.iterdir()):
        return sub2
    return None


def detect_backup() -> dict:
    """Verifica se há um backup carregável na pasta de backup padrão.

    Retorna dados para a interface decidir se oferece o carregamento:
        {found: bool, path: str, diaries: [nomes], count: int}
    """
    root = _find_diaries_root(backup_root())
    if root is None:
        return {"found": False, "path": str(backup_root()), "diaries": [], "count": 0}
    nomes = []
    for p in sorted(root.iterdir()):
        if _is_diary_dir(p):
            meta = p / "meta.json"
            name = p.name
            if meta.exists():
                try:
                    import json
                    name = json.loads(meta.read_text(encoding="utf-8")).get("name", p.name)
                except (OSError, ValueError):
                    pass
            nomes.append(name)
    return {"found": bool(nomes), "path": str(root), "diaries": nomes, "count": len(nomes)}


def import_from_folder(folder_path: str, *, replace: bool = False) -> int:
    """Importa diários de uma pasta do computador. Retorna quantos importou.

    A pasta pode ser a raiz de diários, conter uma subpasta 'diarios/' ou ser a
    pasta de backup. Merge seguro por padrão (não sobrescreve diários de mesmo
    id, a menos que replace=True).
    """
    folder = Path(folder_path).expanduser()
    root = _find_diaries_root(folder)
    if root is None:
        raise ValueError(
            "Nenhum diário encontrado nessa pasta. Aponte para a pasta que contém "
            "os diários (ou uma pasta 'diarios'/'backup')."
        )
    DIARIES_DIR.mkdir(parents=True, exist_ok=True)
    imported = 0
    for src in sorted(root.iterdir()):
        if not _is_diary_dir(src):
            continue
        dest = DIARIES_DIR / src.name
        if dest.exists():
            if not replace:
                continue
            shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(src, dest)
        imported += 1
    return imported


def export_zip() -> tuple[bytes, str]:
    """Gera um .zip em memória com todos os diários. Retorna (bytes, nome)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if DIARIES_DIR.exists():
            for path in DIARIES_DIR.rglob("*"):
                if path.is_file():
                    arcname = Path("diarios") / path.relative_to(DIARIES_DIR)
                    zf.write(path, arcname.as_posix())
    buf.seek(0)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return buf.getvalue(), f"WorklogAI-backup-{stamp}.zip"


def import_zip(data: bytes, *, replace: bool = False) -> int:
    """Importa diários de um .zip. Retorna o número de diários importados.

    - replace=False (padrão): diários existentes com o mesmo id são mantidos;
      apenas os ausentes são adicionados (merge seguro, não sobrescreve).
    - replace=True: substitui diários de mesmo id pelos do arquivo.
    """
    DIARIES_DIR.mkdir(parents=True, exist_ok=True)
    imported: set[str] = set()
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        for name in names:
            # Espera caminhos como "diarios/<id>/...".
            parts = Path(name).parts
            if len(parts) < 2 or parts[0] != "diarios":
                continue
            diary_id = parts[1]
            target = DIARIES_DIR / diary_id
            if target.exists() and not replace:
                continue
            imported.add(diary_id)

        if replace:
            for diary_id in imported:
                shutil.rmtree(DIARIES_DIR / diary_id, ignore_errors=True)

        for name in names:
            parts = Path(name).parts
            if len(parts) < 2 or parts[0] != "diarios":
                continue
            if parts[1] not in imported:
                continue
            if name.endswith("/"):
                continue
            rel = Path(*parts[1:])  # sem o prefixo "diarios/"
            out = DIARIES_DIR / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(name) as src, out.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    return len(imported)
