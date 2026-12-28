"""Persistência dos relatórios gerados, um arquivo Markdown por geração.

Cada relatório fica em <diário ativo>/relatorios/ com nome baseado no período
e no instante da geração, para nunca sobrescrever um anterior. Assim os
relatórios entram no backup e sobrevivem mesmo que o programa seja apagado.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import diaries


def _safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", text).strip("-") or "relatorio"


def save_report(*, text: str, period_label: str, entry_count: int, model: str) -> Path:
    """Grava o relatório gerado e retorna o caminho do arquivo."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"{stamp}_{_safe(period_label)}.md"
    path = diaries.reports_dir() / name

    header = (
        f"# Relatório — {period_label}\n\n"
        f"- **Gerado em:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n"
        f"- **Modelo:** {model}\n"
        f"- **Entradas:** {entry_count}\n\n"
        "---\n\n"
    )
    path.write_text(header + text + "\n", encoding="utf-8")
    return path


def list_reports() -> list[dict]:
    """Lista os relatórios salvos do diário ativo, mais recentes primeiro."""
    d = diaries.reports_dir()
    items = []
    for p in sorted(d.glob("*.md"), reverse=True):
        items.append({
            "file": p.name,
            "size": p.stat().st_size,
            "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds"),
        })
    return items
