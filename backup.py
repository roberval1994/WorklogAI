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
