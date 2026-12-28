"""Registro em Markdown das tentativas de gerar relatório.

Cada tentativa vira um bloco em <diário ativo>/logs/relatorio.md, com data/hora,
modelo, período, número de entradas e o resultado (sucesso ou erro detalhado da
API). Serve para diagnosticar problemas com a API do Gemini. Como cada diário
tem sua própria pasta de logs, o diagnóstico fica separado por atividade.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import diaries


def log_file() -> Path:
    """Caminho do log do diário ATIVO."""
    return diaries.logs_dir() / "relatorio.md"


def _ensure(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(
            "# Log de geração de relatórios\n\n"
            "Registro das tentativas de gerar relatório com o Gemini, "
            "incluindo erros detalhados para diagnóstico.\n",
            encoding="utf-8",
        )


def log_attempt(
    *,
    period: str,
    model: str,
    entry_count: int,
    status: str,
    detail: str = "",
) -> None:
    """Acrescenta um bloco ao log do diário ativo.

    status: 'SUCESSO' ou 'ERRO'.
    detail: mensagem/stack ou trecho da resposta da API (em caso de erro),
            ou um resumo curto em caso de sucesso.
    """
    path = log_file()
    _ensure(path)
    when = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    icon = "✅" if status == "SUCESSO" else "❌"

    bloco = [
        f"\n## {icon} {when} — {status}",
        "",
        f"- **Período:** {period}",
        f"- **Modelo:** {model}",
        f"- **Entradas:** {entry_count}",
    ]
    if detail:
        bloco.append("")
        bloco.append("**Detalhe:**")
        bloco.append("")
        bloco.append("```")
        # Evita que crases no detalhe quebrem o bloco de código.
        bloco.append(detail.replace("```", "ʼʼʼ"))
        bloco.append("```")
    bloco.append("")

    with path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(bloco))
