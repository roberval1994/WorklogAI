"""Armazenamento das entradas do diário em arquivos JSON, um por mês.

Cada mês vira um arquivo em data/AAAA-MM.json contendo uma lista de entradas:
    [
        {"id": "...", "timestamp": "2026-11-03T14:22:10", "text": "..."},
        ...
    ]

Usar um arquivo por mês mantém a leitura rápida para relatórios mensais e
evita carregar o histórico inteiro de uma vez.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import date, datetime
from pathlib import Path

import diaries


def _data_dir() -> Path:
    """Pasta de dados do diário ATIVO (criada sob demanda)."""
    return diaries.data_dir()


def _ensure_data_dir() -> None:
    _data_dir()  # data_dir() já cria a pasta


def _month_file(year: int, month: int) -> Path:
    return _data_dir() / f"{year:04d}-{month:02d}.json"


def _read_month(year: int, month: int) -> list[dict]:
    path = _month_file(year, month)
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return data
        return []
    except (json.JSONDecodeError, OSError):
        # Arquivo corrompido ou ilegível: não derruba o app, retorna vazio.
        return []


def _write_month(year: int, month: int, entries: list[dict]) -> None:
    _ensure_data_dir()
    path = _month_file(year, month)
    tmp = path.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(entries, fh, ensure_ascii=False, indent=2)
    # Escrita atômica: grava em tmp e renomeia, evitando arquivo parcial.
    os.replace(tmp, path)


def add_entry(text: str, when: datetime | None = None) -> dict:
    """Salva uma nova entrada e retorna o registro criado."""
    when = when or datetime.now()
    entry = {
        "id": uuid.uuid4().hex,
        "timestamp": when.isoformat(timespec="seconds"),
        "text": text.strip(),
    }
    entries = _read_month(when.year, when.month)
    entries.append(entry)
    entries.sort(key=lambda e: e.get("timestamp", ""))
    _write_month(when.year, when.month, entries)
    diaries.touch_active()
    return entry


def get_entries_for_month(year: int, month: int) -> list[dict]:
    """Retorna as entradas de um mês, ordenadas por data/hora."""
    entries = _read_month(year, month)
    entries.sort(key=lambda e: e.get("timestamp", ""))
    return entries


def _iter_months(start: date, end: date):
    """Gera pares (ano, mês) de start até end, inclusive."""
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        yield y, m
        if m == 12:
            y, m = y + 1, 1
        else:
            m += 1


def get_entries_in_range(start: date, end: date) -> list[dict]:
    """Retorna as entradas entre start e end (inclusive), ordenadas.

    start/end são datas (sem hora). A comparação inclui o dia inteiro de `end`.
    """
    result: list[dict] = []
    for year, month in _iter_months(start, end):
        for entry in _read_month(year, month):
            ts = entry.get("timestamp", "")
            try:
                entry_date = datetime.fromisoformat(ts).date()
            except ValueError:
                continue
            if start <= entry_date <= end:
                result.append(entry)
    result.sort(key=lambda e: e.get("timestamp", ""))
    return result


def list_available_months() -> list[str]:
    """Lista os meses que possuem arquivo de dados, mais recente primeiro.

    Formato dos itens: 'AAAA-MM'.
    """
    _ensure_data_dir()
    months = []
    for path in _data_dir().glob("*.json"):
        name = path.stem  # AAAA-MM
        parts = name.split("-")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            months.append(name)
    months.sort(reverse=True)
    return months


def delete_entry(entry_id: str) -> bool:
    """Remove a entrada com o id informado. Retorna True se removeu.

    Procura em todos os meses disponíveis, já que o id não carrega a data.
    Se o mês ficar sem entradas, o arquivo vazio ([]) é mantido — simples e
    suficiente para este uso local.
    """
    _ensure_data_dir()
    for path in _data_dir().glob("*.json"):
        name = path.stem  # AAAA-MM
        parts = name.split("-")
        if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
            continue
        year, month = int(parts[0]), int(parts[1])
        entries = _read_month(year, month)
        remaining = [e for e in entries if e.get("id") != entry_id]
        if len(remaining) != len(entries):
            _write_month(year, month, remaining)
            diaries.touch_active()
            return True
    return False
