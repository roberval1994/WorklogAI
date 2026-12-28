"""Servidor Flask do WorklogAI.

Rotas principais:
    GET  /                      -> interface web
    POST /api/entries           -> cria nova entrada {text} no diário ativo
    GET  /api/entries?month=AAAA-MM  -> lista entradas do mês
    DELETE /api/entries/<id>    -> remove uma entrada
    GET  /api/months            -> meses disponíveis
    GET/POST /api/config        -> status/gravação da chave, modelo e backup
    GET  /api/diaries           -> lista diários + qual está ativo
    POST /api/diaries           -> cria diário {name}
    POST /api/diaries/active     -> troca o diário ativo {id}
    POST /api/diaries/<id>/rename -> renomeia {name}
    DELETE /api/diaries/<id>    -> exclui um diário
    GET  /api/reports           -> relatórios salvos do diário ativo
    GET  /api/backup/export     -> baixa .zip com todos os diários
    POST /api/backup/import     -> restaura a partir de um .zip
    GET  /log                   -> log em Markdown das gerações de relatório
    POST /api/report            -> gera relatório via Gemini
"""

from __future__ import annotations

import os
from datetime import date, datetime

from flask import Flask, jsonify, render_template, request, send_file

import config

# Carrega o .env (se existir) antes de qualquer uso das variáveis de ambiente,
# para que a GEMINI_API_KEY fique disponível sem precisar defini-la na mão.
config.load_env()

import backup
import diaries
import logger
import reports
import settings
import storage
from gemini import GeminiError, current_model, generate

app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/entries")
def create_entry():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"error": "A entrada não pode ser vazia."}), 400
    entry = storage.add_entry(text)
    return jsonify(entry), 201


@app.get("/api/entries")
def list_entries():
    month = request.args.get("month", "")
    try:
        year, mon = _parse_month(month)
    except ValueError:
        return jsonify({"error": "Parâmetro 'month' inválido. Use AAAA-MM."}), 400
    entries = storage.get_entries_for_month(year, mon)
    return jsonify({"entries": entries})


@app.delete("/api/entries/<entry_id>")
def delete_entry(entry_id: str):
    removed = storage.delete_entry(entry_id)
    if not removed:
        return jsonify({"error": "Entrada não encontrada."}), 404
    return jsonify({"deleted": entry_id})


@app.get("/api/months")
def available_months():
    return jsonify({"months": storage.list_available_months()})


@app.get("/api/config")
def get_config():
    """Estado da configuração, sem expor a chave em si.

    Retorna apenas se há chave, de onde ela vem, o modelo em uso e uma
    prévia mascarada (últimos 4 caracteres) para a pessoa se situar.
    """
    key = settings.get_api_key()
    masked = f"••••••••{key[-4:]}" if len(key) >= 4 else ("••••" if key else "")
    return jsonify({
        "has_key": bool(key),
        "key_source": settings.key_source(),
        "key_preview": masked,
        "model": settings.get_model(),
        "env_key": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
    })


@app.post("/api/config")
def save_config_route():
    """Salva a chave e/ou o modelo informados pela pessoa no config.json."""
    data = request.get_json(silent=True) or {}
    api_key = data.get("api_key")
    model = data.get("model")

    if api_key is not None and not str(api_key).strip():
        return jsonify({"error": "A chave não pode ser vazia."}), 400

    try:
        settings.save_config(
            api_key=str(api_key) if api_key is not None else None,
            model=str(model) if model else None,
        )
    except OSError as exc:
        return jsonify({"error": f"Não foi possível salvar a configuração: {exc}"}), 500

    key = settings.get_api_key()
    masked = f"••••••••{key[-4:]}" if len(key) >= 4 else ("••••" if key else "")
    return jsonify({
        "saved": True,
        "has_key": bool(key),
        "key_source": settings.key_source(),
        "key_preview": masked,
        "model": settings.get_model(),
    })


@app.get("/log")
def view_log():
    """Mostra o log de geração de relatórios do diário ativo (Markdown cru)."""
    path = logger.log_file()
    if path.exists():
        content = path.read_text(encoding="utf-8")
    else:
        content = "Nenhuma tentativa de relatório registrada ainda."
    return content, 200, {"Content-Type": "text/plain; charset=utf-8"}


# ---------------------------------------------------------------------------
# Diários
# ---------------------------------------------------------------------------
@app.get("/api/diaries")
def list_diaries_route():
    return jsonify({
        "diaries": diaries.list_diaries(),
        "active": diaries.active_id(),
    })


@app.post("/api/diaries")
def create_diary_route():
    data = request.get_json(silent=True) or {}
    try:
        meta = diaries.create_diary(data.get("name", ""))
        diaries.set_active(meta["id"])
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    backup.auto_backup()
    return jsonify({"diary": meta, "active": diaries.active_id()}), 201


@app.post("/api/diaries/active")
def set_active_route():
    data = request.get_json(silent=True) or {}
    try:
        meta = diaries.set_active(data.get("id", ""))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
    return jsonify({"diary": meta, "active": diaries.active_id()})


@app.post("/api/diaries/<diary_id>/rename")
def rename_diary_route(diary_id: str):
    data = request.get_json(silent=True) or {}
    try:
        meta = diaries.rename_diary(diary_id, data.get("name", ""))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    backup.auto_backup()
    return jsonify({"diary": meta})


@app.delete("/api/diaries/<diary_id>")
def delete_diary_route(diary_id: str):
    try:
        new_active = diaries.delete_diary(diary_id)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    backup.auto_backup()
    return jsonify({"deleted": diary_id, "active": new_active})


# ---------------------------------------------------------------------------
# Relatórios salvos e backup
# ---------------------------------------------------------------------------
@app.get("/api/reports")
def list_reports_route():
    return jsonify({"reports": reports.list_reports()})


@app.get("/api/backup/detect")
def detect_backup_route():
    """Informa se há um backup carregável e se o app está 'vazio'."""
    info = backup.detect_backup()
    info["fresh"] = diaries.is_fresh()
    return jsonify(info)


@app.post("/api/backup/load")
def load_backup_route():
    """Carrega os diários do backup padrão.

    Por padrão usa replace=True: o backup deve prevalecer sobre o diário vazio
    que o app cria automaticamente numa instalação nova. O usuário só chega aqui
    tendo pedido explicitamente para carregar o backup.
    """
    arg = request.args.get("replace", "").lower()
    replace = arg not in ("0", "false", "no")  # padrão: True
    try:
        count = backup.import_from_folder(backup.backup_root().as_posix(), replace=replace)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
    diaries.reload()
    return jsonify({"imported": count, "active": diaries.active_id()})


@app.post("/api/backup/import-folder")
def import_folder_route():
    """Importa diários de uma pasta do computador informada pela pessoa."""
    data = request.get_json(silent=True) or {}
    folder = (data.get("path") or "").strip()
    replace = bool(data.get("replace"))
    if not folder:
        return jsonify({"error": "Informe o caminho de uma pasta."}), 400
    try:
        count = backup.import_from_folder(folder, replace=replace)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except OSError as exc:
        return jsonify({"error": f"Não foi possível ler a pasta: {exc}"}), 400
    diaries.reload()
    backup.auto_backup()
    return jsonify({"imported": count, "active": diaries.active_id()})


@app.get("/api/backup/export")
def export_backup_route():
    import io

    data, filename = backup.export_zip()
    return send_file(
        io.BytesIO(data),
        mimetype="application/zip",
        as_attachment=True,
        download_name=filename,
    )


@app.post("/api/backup/import")
def import_backup_route():
    replace = request.args.get("replace", "").lower() in ("1", "true", "yes")
    if "file" in request.files:
        data = request.files["file"].read()
    else:
        data = request.get_data()
    if not data:
        return jsonify({"error": "Nenhum arquivo enviado."}), 400
    try:
        count = backup.import_zip(data, replace=replace)
    except Exception as exc:  # noqa: BLE001 - arquivo inválido vira erro amigável
        return jsonify({"error": f"Arquivo inválido: {exc}"}), 400
    return jsonify({"imported": count, "active": diaries.active_id()})


@app.post("/api/report")
def report():
    data = request.get_json(silent=True) or {}
    mode = data.get("mode", "month")

    try:
        if mode == "range":
            start = date.fromisoformat(data.get("start", ""))
            end = date.fromisoformat(data.get("end", ""))
            if end < start:
                return jsonify({"error": "A data final é anterior à inicial."}), 400
            entries = storage.get_entries_in_range(start, end)
            period_label = f"{start.isoformat()} a {end.isoformat()}"
        else:
            year, mon = _parse_month(data.get("month", ""))
            entries = storage.get_entries_for_month(year, mon)
            period_label = f"{year:04d}-{mon:02d}"
    except ValueError:
        return jsonify({"error": "Datas inválidas. Verifique o período."}), 400

    if not entries:
        return jsonify({"error": "Nenhuma entrada encontrada nesse período."}), 404

    prompt = _build_prompt(entries, period_label)
    model = current_model()

    try:
        text = generate(prompt)
    except GeminiError as exc:
        logger.log_attempt(
            period=period_label,
            model=model,
            entry_count=len(entries),
            status="ERRO",
            detail=getattr(exc, "detail", str(exc)),
        )
        return jsonify({"error": str(exc)}), 502

    logger.log_attempt(
        period=period_label,
        model=model,
        entry_count=len(entries),
        status="SUCESSO",
        detail=f"Relatório gerado com {len(text)} caracteres.",
    )

    # Salva o relatório em arquivo (entra no backup) e espelha o backup.
    saved = reports.save_report(
        text=text, period_label=period_label, entry_count=len(entries), model=model
    )
    backup.auto_backup()

    return jsonify({
        "report": text,
        "period": period_label,
        "entry_count": len(entries),
        "saved_as": saved.name,
    })


def _parse_month(value: str) -> tuple[int, int]:
    """Converte 'AAAA-MM' em (ano, mês). Vazio => mês atual."""
    if not value:
        today = date.today()
        return today.year, today.month
    parts = value.split("-")
    if len(parts) != 2:
        raise ValueError("formato inválido")
    year, month = int(parts[0]), int(parts[1])
    if not (1 <= month <= 12):
        raise ValueError("mês fora do intervalo")
    return year, month


def _build_prompt(entries: list[dict], period_label: str) -> str:
    """Monta o prompt do relatório a partir das entradas."""
    linhas = []
    for e in entries:
        ts = e.get("timestamp", "")
        try:
            quando = datetime.fromisoformat(ts).strftime("%d/%m/%Y %H:%M")
        except ValueError:
            quando = ts
        linhas.append(f"- [{quando}] {e.get('text', '')}")
    anotacoes = "\n".join(linhas)

    return (
        "Você é um assistente que escreve relatórios de atividades em português "
        "do Brasil. Com base nas anotações de um diário de trabalho abaixo, "
        f"referentes ao período {period_label}, escreva um relatório claro e "
        "organizado.\n\n"
        "O relatório deve conter:\n"
        "1. Um resumo executivo em 2 ou 3 frases.\n"
        "2. As principais atividades agrupadas por tema.\n"
        "3. Resultados ou entregas relevantes, se houver.\n"
        "4. Pontos em aberto ou próximos passos, se mencionados.\n\n"
        "Use apenas as informações das anotações; não invente fatos. "
        "Escreva em Markdown.\n\n"
        "Anotações:\n"
        f"{anotacoes}\n"
    )


if __name__ == "__main__":
    import sys

    # Empacotado (.exe): sem debug/reloader, que não funcionam sob PyInstaller.
    frozen = getattr(sys, "frozen", False)
    # Local apenas: acessível em http://127.0.0.1:5000
    app.run(host="127.0.0.1", port=5000, debug=not frozen, use_reloader=not frozen)
