"""Наскрізний запуск main() з імітацією сайту, без доступу до мережі."""

from datetime import date

import pandas as pd
from pypdf import PdfReader

import main
from conftest import FILE_REG_BROKEN, FILE_REG_OLD, FILE_REREG_W48, calls_to

TODAY = date(2026, 12, 4)


def run(tmp_path, *extra):
    out = tmp_path / "out" / "report.pdf"
    code = main.main(["--out", str(out), "--data-dir", str(tmp_path / "raw"), *extra], today=TODAY)
    return code, out


def test_end_to_end(mocked_site, tmp_path, caplog):
    code, out = run(tmp_path)
    assert code == 0

    # 1. Повторно не завантажуються старі файли й файли перереєстрації
    assert calls_to(mocked_site, FILE_REG_OLD) == 0
    assert calls_to(mocked_site, FILE_REREG_W48) == 0
    # API запитано з запасом у 21 день до початку періоду
    first = next(c for c in mocked_site.calls if "/materials" in c.request.url)
    assert "after=2026-05-14" in first.request.url

    # 2-3. Об'єднаний перелік без дублів, від нових до старих
    df = pd.read_csv(out.parent / "applications.csv", keep_default_na=False)
    assert len(df) == 6  # 4 + 3 - 1 дубль
    dates = pd.to_datetime(df["date"], format="%d.%m.%Y")
    assert dates.is_monotonic_decreasing
    assert df.iloc[0]["trade_name"] == "Невідомий"  # 27.11
    assert df.iloc[-1]["trade_name"] == "Гепарин-Дарниця"  # 16.11
    assert "Перереєстр" not in set(df["trade_name"])
    assert list(df.columns) == ["date", "trade_name", "inn", "form", "applicant"]

    # 4-6. Діаграми та PDF
    for name in ("weekly", "applicants", "inn"):
        assert (out.parent / "charts" / f"{name}.png").exists()
    text = " ".join(" ".join(p.extract_text() for p in PdfReader(out).pages).split())
    assert "Повний перелік заяв (6)" in text
    assert "04.06.2026 – 04.12.2026" in text
    assert "по 27.11.2026" in text
    assert 'АТ "Фармак"' in text

    # Зламаний DOCX і публікація без файлу потрапляють у лог, але не зупиняють звіт
    assert FILE_REG_BROKEN in caplog.text
    assert "Немає DOCX" in caplog.text


def test_include_reregistration(mocked_site, tmp_path):
    code, out = run(tmp_path, "--include-reregistration")
    assert code == 0
    assert calls_to(mocked_site, FILE_REREG_W48) == 1
    df = pd.read_csv(out.parent / "applications.csv", keep_default_na=False)
    assert len(df) == 7
    assert "Перереєстр" in set(df["trade_name"])


def test_second_run_uses_cache(mocked_site, tmp_path):
    run(tmp_path)
    n = len(mocked_site.calls)
    run(tmp_path)
    file_calls = [c for c in mocked_site.calls[n:] if "/files/" in c.request.url]
    assert file_calls == []  # усі DOCX узято з кешу, API запитується знову

    m = len(mocked_site.calls)
    run(tmp_path, "--no-cache")
    assert any("AAA111" in c.request.url for c in mocked_site.calls[m:])


def test_months_option(mocked_site, tmp_path):
    # --months 18: період починається з 04.06.2025, тому старий перелік (25-29.05.2026) теж потрапляє
    code, out = run(tmp_path, "--months", "18")
    assert code == 0
    assert calls_to(mocked_site, FILE_REG_OLD) == 1
    first = next(c for c in mocked_site.calls if "/materials" in c.request.url)
    assert "after=2025-05-14" in first.request.url


def test_no_data_returns_error(mocked_site, tmp_path, caplog):
    code = main.main(["--out", str(tmp_path / "r.pdf"), "--data-dir", str(tmp_path / "raw")], today=date(2027, 12, 1))
    assert code == 1
    assert not (tmp_path / "r.pdf").exists()
    assert "Не знайдено жодної заяви" in caplog.text
