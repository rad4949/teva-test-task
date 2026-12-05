"""Спільні фікстури: генерація DOCX та імітація сайту dec.gov.ua (WordPress REST API)."""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest
import responses
from docx import Document
from responses import matchers

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dec_report import scraper  # noqa: E402

HEADER = ("Дата заявки", "Торгова назва", "МНН", "Форма випуску", "Заявник")
FILES = f"{scraper.BASE_URL}/files"


def docx_bytes(rows, header=HEADER, title="Перелік реєстраційних форм") -> bytes:
    doc = Document()
    doc.add_paragraph(title)
    table = doc.add_table(rows=1, cols=len(header))
    for cell, text in zip(table.rows[0].cells, header, strict=True):
        cell.text = text
    for row in rows:
        for cell, text in zip(table.add_row().cells, row, strict=True):
            cell.text = text
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture
def make_docx(tmp_path):
    def _make(rows, header=HEADER, name="list.docx") -> Path:
        path = tmp_path / name
        path.write_bytes(docx_bytes(rows, header))
        return path

    return _make


def wp_post(post_id, published, kind, start, end, file_url=None) -> dict:
    """Публікація у форматі, який повертає /wp-json/wp/v2/materials."""
    title = f"Перелік реєстраційних форм, що були подані на державну {kind} в період з {start} по {end}"
    content = f'<div class="dec-doc"><b>{title}</b>'
    if file_url:
        content += (
            f'<a class="dec-doc__btn" href="{file_url}" download>Завантажити</a>'
            f'<a href="https://www.dec.gov.ua/materials/x/">Детальніше</a>'
        )
    content += "</div>"
    return {
        "id": post_id,
        "date": published,
        "link": f"https://www.dec.gov.ua/materials/post-{post_id}/",
        "title": {"rendered": title.replace('"', "&quot;")},
        "content": {"rendered": content, "protected": False},
    }


# Сценарій сайту: "сьогодні" 04.12.2026, період 6 міс., тобто з 04.06.2026
FILE_REG_W48 = f"{FILES}/AAA111/applicant-41-23-11-2026.docx"
FILE_REREG_W48 = f"{FILES}/BBB222/applicant-41-23-11-2026-1.docx"
FILE_REG_W47 = f"{FILES}/CCC333/applicant-41-16-11-2026.docx"
FILE_REG_BROKEN = f"{FILES}/DDD444/applicant-41-09-11-2026.docx"
FILE_REG_OLD = f"{FILES}/EEE555/r1.docx"

ROWS_REG_W48 = [
    (
        "23.11.2026",
        "Локсицил КВ",
        "amoxicillin and enzyme inhibitor",
        "таблетки, вкриті плівковою оболонкою, 500 мг+125 мг",
        "ALLIAPHARM EUROPE LLC, Hungary",
    ),
    ("24.11.2026", "Гепатромб", "heparin", "гель, 1000 МО/г по 40 г у тубі", 'ТОВ "ДКП "Фармацевтична фабрика"'),
    ("24.11.2026", "Дексаллія", "Dexketoprofen trometamol", "таблетки, 25 мг", "ALLIAPHARM EUROPE LLC, Hungary"),
    ("27.11.2026", "Невідомий", "-", "розчин", 'АТ "Фармак", Україна'),
]
ROWS_REREG_W48 = [
    ("25.11.2026", "Перереєстр", "ibuprofen", "таблетки", "Acino AG, GERMANY"),
]
ROWS_REG_W47 = [
    ("16.11.2026", "Гепарин-Дарниця", "Heparin", "розчин для ін'єкцій", 'АТ "Фармак"'),
    ("20.11.2026", "Тікаріно", "ticagrelor", "таблетки, 90 мг", "Acino AG, GERMANY"),
    # дубль рядка з іншого переліку, має бути видалений
    ("24.11.2026", "Гепатромб", "heparin", "гель, 1000 МО/г по 40 г у тубі", 'ТОВ "ДКП "Фармацевтична фабрика"'),
]

PAGE_1 = [
    wp_post(10, "2026-11-30T15:59:54", "реєстрацію", "23.11.2026", "27.11.2026", FILE_REG_W48),
    wp_post(11, "2026-11-30T15:59:54", "перереєстрацію", "23.11.2026", "27.11.2026", FILE_REREG_W48),
    wp_post(12, "2026-11-24T10:31:25", "реєстрацію", "16.11.2026", "20.11.2026", FILE_REG_W47),
]
PAGE_2 = [
    wp_post(13, "2026-11-16T10:00:00", "реєстрацію", "09.11.2026", "13.11.2026", FILE_REG_BROKEN),
    wp_post(14, "2026-11-09T10:00:00", "реєстрацію", "02.11.2026", "06.11.2026"),  # без файлу
    # період закінчився до початку аналізу, тому файл не повинен завантажуватися
    wp_post(15, "2026-06-03T10:00:00", "реєстрацію", "25.05.2026", "29.05.2026", FILE_REG_OLD),
]


@pytest.fixture
def mocked_site():
    """Імітація dec.gov.ua: категорія, 2 сторінки публікацій, DOCX-файли."""
    with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:
        rsps.get(
            f"{scraper.API_URL}/applicant",
            match=[matchers.query_param_matcher({"slug": scraper.CATEGORY_SLUG})],
            json=[{"id": 41, "count": 603, "slug": scraper.CATEGORY_SLUG}],
        )
        for page, posts in ((1, PAGE_1), (2, PAGE_2)):
            rsps.get(
                f"{scraper.API_URL}/materials",
                match=[matchers.query_param_matcher({"applicant": "41", "page": str(page)}, strict_match=False)],
                body=json.dumps(posts, ensure_ascii=False),
                content_type="application/json; charset=UTF-8",
                headers={"X-WP-Total": str(len(PAGE_1) + len(PAGE_2)), "X-WP-TotalPages": "2"},
            )
        docx_ct = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        rsps.get(FILE_REG_W48, body=docx_bytes(ROWS_REG_W48), content_type=docx_ct)
        rsps.get(FILE_REREG_W48, body=docx_bytes(ROWS_REREG_W48), content_type=docx_ct)
        rsps.get(FILE_REG_W47, body=docx_bytes(ROWS_REG_W47), content_type=docx_ct)
        rsps.get(FILE_REG_BROKEN, body=b"<html>not a docx</html>", content_type=docx_ct)
        rsps.get(FILE_REG_OLD, body=docx_bytes(ROWS_REG_W47), content_type=docx_ct)
        yield rsps


@pytest.fixture(autouse=True)
def no_delay(monkeypatch):
    monkeypatch.setattr(scraper, "REQUEST_DELAY", 0)


def calls_to(rsps, url: str) -> int:
    return sum(1 for c in rsps.calls if c.request.url.split("?")[0] == url)
