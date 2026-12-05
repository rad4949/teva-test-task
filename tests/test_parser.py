from datetime import date

from docx import Document

from dec_report import parser


def test_parse_basic(make_docx):
    p = make_docx(
        [
            ("23.11.2026", "Локсицил КВ", "amoxicillin", "таблетки,\n500 мг", "ALLIAPHARM EUROPE LLC, Hungary"),
            ("24.11.2026", "Гепатромб", "heparin", "гель", 'ТОВ "ДКП"'),
        ]
    )
    rows = parser.parse_docx(p)
    assert len(rows) == 2
    assert rows[0] == {
        "date": date(2026, 11, 23),
        "trade_name": "Локсицил КВ",
        "inn": "amoxicillin",
        "form": "таблетки, 500 мг",  # переноси рядків замінюються пробілом
        "applicant": "ALLIAPHARM EUROPE LLC, Hungary",
    }


def test_skips_empty_and_bad_date_rows(make_docx, caplog):
    p = make_docx(
        [
            ("", "", "", "", ""),
            ("не дата", "X", "Y", "Z", "W"),
            ("  24.11.2026 ", "A", "B", "C", "D"),
        ]
    )
    rows = parser.parse_docx(p)
    assert [r["trade_name"] for r in rows] == ["A"]
    assert "некоректною датою" in caplog.text


def test_reordered_columns(make_docx):
    header = ("Заявник", "МНН", "Дата заявки", "Торгова назва", "Форма випуску")
    rows = parser.parse_docx(make_docx([("ТОВ А", "heparin", "24.11.2026", "Гепатромб", "гель")], header))
    assert rows[0]["inn"] == "heparin"
    assert rows[0]["applicant"] == "ТОВ А"
    assert rows[0]["date"] == date(2026, 11, 24)


def test_header_case_insensitive(make_docx):
    header = ("ДАТА ЗАЯВКИ", "ТОРГОВА НАЗВА", "МНН", "ФОРМА ВИПУСКУ", "ЗАЯВНИК")
    assert len(parser.parse_docx(make_docx([("01.12.2026", "A", "B", "C", "D")], header))) == 1


def test_table_without_known_header(make_docx, caplog):
    header = ("Колонка 1", "Колонка 2", "Колонка 3", "Колонка 4", "Колонка 5")
    rows = parser.parse_docx(make_docx([("01.12.2026", "A", "B", "C", "D")], header))
    assert rows == []
    assert "не знайдено заголовок" in caplog.text


def test_document_without_tables(tmp_path):
    p = tmp_path / "empty.docx"
    doc = Document()
    doc.add_paragraph("Перелік порожній")
    doc.save(p)
    assert parser.parse_docx(p) == []


def test_title_row_before_header(tmp_path):
    """Рядок-назва всередині таблиці перед заголовком пропускається."""
    p = tmp_path / "t.docx"
    doc = Document()
    t = doc.add_table(rows=0, cols=5)
    for row in [
        ("Перелік", "", "", "", ""),
        ("Дата заявки", "Торгова назва", "МНН", "Форма випуску", "Заявник"),
        ("02.12.2026", "A", "B", "C", "D"),
    ]:
        for cell, text in zip(t.add_row().cells, row, strict=True):
            cell.text = text
    doc.save(p)
    assert [r["trade_name"] for r in parser.parse_docx(p)] == ["A"]
