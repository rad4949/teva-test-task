"""Розбір DOCX-файлу з переліком заяв (одна таблиця, 5 колонок)."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path

from docx import Document

log = logging.getLogger(__name__)

COLUMNS = ["date", "trade_name", "inn", "form", "applicant"]

# Пошук колонки за фрагментом заголовка (не залежить від порядку колонок)
HEADER_KEYS = {
    "date": "дата",
    "trade_name": "торгов",
    "inn": "мнн",
    "form": "форма",
    "applicant": "заявник",
}

DATE_RE = re.compile(r"\d{2}\.\d{2}\.\d{4}")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _map_header(cells: list[str]) -> dict[str, int] | None:
    lowered = [c.lower() for c in cells]
    mapping = {}
    for field, key in HEADER_KEYS.items():
        idx = next((i for i, c in enumerate(lowered) if key in c), None)
        if idx is None:
            return None
        mapping[field] = idx
    return mapping


def parse_docx(path: Path) -> list[dict]:
    """Повертає список рядків-словників з полями COLUMNS. Поле date має тип datetime.date."""
    doc = Document(str(path))
    rows: list[dict] = []
    for table in doc.tables:
        mapping = None
        for tr in table.rows:
            cells = [_clean(c.text) for c in tr.cells]
            if mapping is None:
                mapping = _map_header(cells)
                continue  # рядок-заголовок або сміття до нього
            if not any(cells):
                continue
            raw_date = cells[mapping["date"]]
            m = DATE_RE.search(raw_date)
            if not m:
                log.warning("%s: пропущено рядок з некоректною датою: %r", path.name, cells)
                continue
            row = {f: cells[i] for f, i in mapping.items()}
            row["date"] = datetime.strptime(m.group(0), "%d.%m.%Y").date()
            rows.append(row)
        if mapping is None:
            log.warning("%s: не знайдено заголовок таблиці", path.name)
    return rows
