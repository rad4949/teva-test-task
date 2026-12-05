"""Збір, аналіз заяв на державну реєстрацію ЛЗ (dec.gov.ua) та формування PDF-звіту.

Запуск:  python main.py            (параметри: python main.py --help)
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, timedelta
from pathlib import Path

from dateutil.relativedelta import relativedelta

from dec_report import analysis, charts, parser, report, scraper

log = logging.getLogger("dec_report")

ROOT = Path(__file__).resolve().parent


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--months", type=int, default=6, help="глибина аналізу в місяцях (за замовчуванням 6)")
    p.add_argument("--out", type=Path, default=ROOT / "output" / "report.pdf", help="шлях до PDF-звіту")
    p.add_argument("--data-dir", type=Path, default=ROOT / "data" / "raw", help="папка для кешу завантажених DOCX")
    p.add_argument("--include-reregistration", action="store_true", help="додати також переліки заяв на перереєстрацію")
    p.add_argument("--no-cache", action="store_true", help="завантажити файли заново, ігноруючи кеш")
    p.add_argument("-v", "--verbose", action="store_true", help="детальний лог")
    return p.parse_args(argv)


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    end = today or date.today()
    start = end - relativedelta(months=args.months)
    log.info("Період аналізу: %s – %s", start.strftime("%d.%m.%Y"), end.strftime("%d.%m.%Y"))

    session = scraper.make_session()
    # Перелік публікується через кілька днів після закінчення тижня, тому беремо запас
    pubs = scraper.fetch_publications(session, published_after=start - timedelta(days=21))
    pubs = [
        p
        for p in pubs
        if (args.include_reregistration or not p.is_reregistration) and (p.period_end is None or p.period_end >= start)
    ]
    log.info("Публікацій для обробки: %d", len(pubs))

    raw_dir = args.data_dir
    rows: list[dict] = []
    n_files = 0
    for pub in sorted(pubs, key=lambda p: p.published):
        if not pub.file_url:
            log.warning("Немає DOCX у публікації: %s (%s)", pub.title, pub.link)
            continue
        try:
            path = scraper.download(session, pub.file_url, raw_dir, use_cache=not args.no_cache)
            items = parser.parse_docx(path)
        except Exception as exc:  # одна зламана публікація не зупиняє звіт
            log.error("Помилка обробки %s: %s", pub.file_url, exc)
            continue
        for it in items:
            it["source"] = pub.file_url
        rows.extend(items)
        n_files += 1
        log.info("  %s: %d заяв", path.name, len(items))

    df = analysis.build_dataframe(rows, start, end)
    if df.empty:
        log.error("Не знайдено жодної заяви за період — звіт не сформовано.")
        return 1
    data_end = max((p.period_end for p in pubs if p.period_end), default=end)
    stats = analysis.compute_stats(df, start, end, data_end=data_end)
    log.info("Заяв за період: %d (заявників: %d, МНН: %d)", stats.total, len(stats.by_applicant), len(stats.by_inn))

    out_dir = args.out.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_df = df.drop(columns=["source"]).assign(date=df["date"].dt.strftime("%d.%m.%Y"))
    csv_df.to_csv(out_dir / "applications.csv", index=False, encoding="utf-8-sig")

    chart_dir = out_dir / "charts"
    chart_dir.mkdir(exist_ok=True)
    chart_files = {
        "applicants": charts.bar_top(
            stats.by_applicant, "Діаграма 1. Топ-15 заявників за кількістю заяв", chart_dir / "applicants.png"
        ),
        "inn": charts.bar_top(stats.by_inn, "Діаграма 2. Топ-15 МНН за кількістю заяв", chart_dir / "inn.png"),
        "weekly": charts.weekly_trend(
            stats.by_week, chart_dir / "weekly.png", "Діаграма 3. Динаміка кількості заяв за тижнями"
        ),
    }

    report.build_pdf(
        args.out,
        df,
        stats,
        chart_files,
        {
            "months": args.months,
            "n_files": n_files,
            "include_rereg": args.include_reregistration,
        },
    )
    log.info("Готово: %s", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
