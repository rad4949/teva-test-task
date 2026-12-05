from datetime import date

import pytest
from pypdf import PdfReader

from dec_report import analysis, charts, report


@pytest.fixture
def sample():
    rows = []
    for i in range(60):  # достатньо, щоб перелік зайняв кілька сторінок
        rows.append(
            {
                "date": date(2026, 11, 1 + i % 28),
                "trade_name": f"Препарат {i}",
                "inn": ["heparin", "ibuprofen", "-"][i % 3],
                "form": "таблетки, вкриті плівковою оболонкою, по 10 таблеток у блістері; " * 3,
                "applicant": [
                    'Товариство з обмеженою відповідальністю "Дуже довга назва компанії"',
                    'АТ "Фармак" <&>',
                    "Acino AG, GERMANY",
                ][i % 3],
                "source": "s",
            }
        )
    start, end = date(2026, 11, 1), date(2026, 11, 30)
    df = analysis.build_dataframe(rows, start, end)
    return df, analysis.compute_stats(df, start, end, data_end=date(2026, 11, 27))


def _png(path):
    return path.exists() and path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_charts_created(sample, tmp_path):
    _, st = sample
    assert _png(charts.bar_top(st.by_applicant, "Топ заявників", tmp_path / "a.png"))
    assert _png(charts.bar_top(st.by_inn, "Топ МНН", tmp_path / "i.png", top=1))
    assert _png(charts.weekly_trend(st.by_week, tmp_path / "w.png"))


def test_short_label_abbreviates_legal_form():
    label = charts._short('Товариство з обмеженою відповідальністю "Фармацевтична компанія "Віола"')
    assert label.startswith('ТОВ "Фармацевтична')
    assert len(charts._short("x " * 100)) <= 48


def test_pdf_report(sample, tmp_path):
    df, st = sample
    files = {
        "weekly": charts.weekly_trend(st.by_week, tmp_path / "w.png"),
        "applicants": charts.bar_top(st.by_applicant, "A", tmp_path / "a.png"),
        "inn": charts.bar_top(st.by_inn, "I", tmp_path / "i.png"),
    }
    out = report.build_pdf(
        tmp_path / "sub" / "r.pdf", df, st, files, {"months": 1, "n_files": 4, "include_rereg": True}
    )

    reader = PdfReader(out)
    text = " ".join(" ".join(p.extract_text() for p in reader.pages).split())  # без переносів
    assert len(reader.pages) >= 4
    # кирилиця збережена як текст (а не "квадрати")
    assert "Заяви на державну реєстрацію лікарських засобів" in text
    assert "та перереєстрацію" in text
    assert "Повний перелік заяв (60)" in text
    assert "Топ-10 заявників" in text and "Топ-10 МНН" in text
    assert "МНН не вказано у 20 заявах" in text
    assert 'АТ "Фармак" <&>' in text  # спецсимволи екрановані, не ламають розмітку
    assert "Препарат 0" in text and "Препарат 59" in text
    # альбомна орієнтація для повного переліку
    last = reader.pages[-1].mediabox
    assert float(last.width) > float(last.height)
