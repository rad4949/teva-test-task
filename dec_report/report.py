from __future__ import annotations

from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from . import style
from .analysis import Stats

ACCENT = colors.HexColor(style.BLUE)
LIGHT = colors.HexColor(style.CANVAS)
GRID = colors.HexColor(style.GRID)
TEXT = colors.HexColor(style.TEXT)
MUTED = colors.HexColor(style.MUTED)
# смуга вгорі сторінки в кольорах логотипу
STRIPE = [colors.HexColor(c) for c in (style.BLUE, style.TEAL, style.GREEN, style.LIME)]


def _register_fonts() -> None:
    pdfmetrics.registerFont(TTFont("Heading", str(style.HEADING_FONT)))
    pdfmetrics.registerFont(TTFont("Body", str(style.BODY_FONT)))
    pdfmetrics.registerFont(TTFont("Body-Bold", str(style.BODY_BOLD_FONT)))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold")


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    s = {
        "title": ParagraphStyle(
            "t", parent=base["Title"], fontName="Heading", fontSize=17, leading=22, alignment=0, textColor=ACCENT
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontName="Heading",
            fontSize=12.5,
            leading=16,
            spaceBefore=8,
            spaceAfter=6,
            textColor=ACCENT,
        ),
        "body": ParagraphStyle("b", parent=base["Normal"], fontName="Body", fontSize=9.5, leading=13, textColor=TEXT),
        "muted": ParagraphStyle(
            "m",
            parent=base["Normal"],
            fontName="Body",
            fontSize=8.5,
            leading=11,
            textColor=MUTED,
        ),
        "cell": ParagraphStyle("c", parent=base["Normal"], fontName="Body", fontSize=7, leading=8.6, textColor=TEXT),
        "cellh": ParagraphStyle(
            "ch", parent=base["Normal"], fontName="Body-Bold", fontSize=7.5, leading=9, textColor=colors.white
        ),
        "kpi_v": ParagraphStyle(
            "kv", parent=base["Normal"], fontName="Heading", fontSize=16, leading=19, textColor=ACCENT
        ),
        "kpi_l": ParagraphStyle("kl", parent=base["Normal"], fontName="Body", fontSize=8, leading=10, textColor=MUTED),
    }
    return s


def _table_style(header_bg=ACCENT) -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), header_bg),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
            ("GRID", (0, 0), (-1, -1), 0.4, GRID),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ]
    )


def _top_table(data: pd.DataFrame, name_header: str, total: int, st, width: float, top: int = 10) -> Table:
    rows = [
        [
            Paragraph("#", st["cellh"]),
            Paragraph(name_header, st["cellh"]),
            Paragraph("Заяв", st["cellh"]),
            Paragraph("Частка", st["cellh"]),
        ]
    ]
    for i, r in enumerate(data.head(top).itertuples(), 1):
        rows.append(
            [
                Paragraph(str(i), st["cell"]),
                Paragraph(escape(r.name), st["cell"]),
                Paragraph(str(r.count), st["cell"]),
                Paragraph(f"{r.count / total:.1%}", st["cell"]),
            ]
        )
    t = Table(rows, colWidths=[8 * mm, width - 38 * mm, 14 * mm, 16 * mm], repeatRows=1)
    t.setStyle(_table_style())
    return t


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Body", 7.5)
    w, h = canvas._pagesize
    seg = w / len(STRIPE)
    for i, c in enumerate(STRIPE):
        canvas.setFillColor(c)
        canvas.rect(i * seg, h - 2.5 * mm, seg + 0.5, 2.5 * mm, stroke=0, fill=1)
    canvas.setFillColor(MUTED)
    canvas.drawString(15 * mm, 8 * mm, "Джерело: Державний експертний центр МОЗ України, dec.gov.ua")
    canvas.drawRightString(w - 15 * mm, 8 * mm, f"Сторінка {doc.page}")
    canvas.restoreState()


def build_pdf(
    out_path: Path,
    df: pd.DataFrame,
    stats: Stats,
    charts: dict[str, Path],
    meta: dict,
) -> Path:
    _register_fonts()
    st = _styles()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    margin = 15 * mm
    doc = BaseDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=16 * mm,
        title="Звіт: заяви на державну реєстрацію ЛЗ",
        author="dec_report",
    )
    pw, ph = A4
    lw, lh = landscape(A4)
    doc.addPageTemplates(
        [
            PageTemplate(
                "portrait",
                [Frame(margin, 16 * mm, pw - 2 * margin, ph - margin - 16 * mm, id="p")],
                pagesize=A4,
                onPage=_footer,
            ),
            PageTemplate(
                "landscape",
                [Frame(margin, 16 * mm, lw - 2 * margin, lh - margin - 16 * mm, id="l")],
                pagesize=landscape(A4),
                onPage=_footer,
            ),
        ]
    )
    width = pw - 2 * margin
    fmt = "%d.%m.%Y"
    story = []

    kind = "державну реєстрацію" + (" та перереєстрацію" if meta.get("include_rereg") else "")
    story += [
        Paragraph("Заяви на державну реєстрацію лікарських засобів", st["title"]),
        Paragraph(
            f"Аналізований період: <b>{stats.period_start:{fmt}} – {stats.period_end:{fmt}}</b> "
            f"(останні {meta['months']} міс.). Тип заяв: {kind}. "
            f"Останній опублікований перелік — по {stats.data_end:{fmt}}.",
            st["body"],
        ),
        Paragraph(
            f"Сформовано {datetime.now():%d.%m.%Y %H:%M}. Опрацьовано публікацій: {meta['n_files']}.", st["muted"]
        ),
        Spacer(1, 6 * mm),
    ]
    nonzero = stats.by_week[stats.by_week["count"] > 0]
    peak = stats.by_week.loc[stats.by_week["count"].idxmax()] if stats.total else None
    kpis = [
        (f"{stats.total}", "заяв усього"),
        (f"{len(stats.by_applicant)}", "заявників"),
        (f"{len(stats.by_inn)}", "різних МНН"),
        (f"{stats.by_week['count'].mean():.1f}", f"заяв/тиждень у середньому ({len(stats.by_week)} тиж.)"),
        (
            f"{int(peak['count'])}" if peak is not None else "—",
            f"максимум за тиждень ({peak['week_start']:{fmt}})" if peak is not None else "максимум за тиждень",
        ),
    ]
    kpi_cells = [[Paragraph(v, st["kpi_v"]) for v, _ in kpis], [Paragraph(label, st["kpi_l"]) for _, label in kpis]]
    kt = Table(kpi_cells, colWidths=[width / len(kpis)] * len(kpis))
    kt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                ("LINEABOVE", (0, 0), (-1, 0), 2, colors.HexColor(style.GREEN)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
            ]
        )
    )
    story += [kt, Spacer(1, 4 * mm)]

    if stats.total:
        top_app = stats.by_applicant.iloc[0]
        top_inn = stats.by_inn.iloc[0]
        top10_share = stats.by_applicant.head(10)["count"].sum() / stats.total
        story.append(
            Paragraph(
                f"Найактивніший заявник — <b>{escape(top_app['name'])}</b> ({top_app['count']} заяв). "
                f"Найчастіше МНН — <b>{escape(top_inn['name'])}</b> ({top_inn['count']}). "
                f"Топ-10 заявників подали {top10_share:.0%} усіх заяв. "
                f"Тижнів із заявами: {len(nonzero)} з {len(stats.by_week)}.",
                st["body"],
            )
        )
        notes = []
        if stats.inn_missing:
            notes.append(f"МНН не вказано у {stats.inn_missing} заявах — їх не враховано в рейтингу МНН.")
        notes.append(
            "Назви заявників для підрахунку уніфіковано (регістр, лапки, орг.-правова форма, "
            "країна в кінці); перший і останній тижні можуть бути неповними."
        )
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph(" ".join(notes), st["muted"]))

    story += [
        Paragraph("Топ-10 заявників", st["h2"]),
        _top_table(stats.by_applicant, "Заявник", stats.total, st, width),
        Paragraph("Топ-10 МНН", st["h2"]),
        _top_table(stats.by_inn, "МНН", stats.total, st, width),
    ]

    wk = [[Paragraph(h, st["cellh"]) for h in ("Тиждень", "Заяв")]]
    for r in stats.by_week.itertuples():
        end = r.week_start + pd.Timedelta(days=6)
        wk.append([Paragraph(f"{r.week_start:{fmt}} – {end:{fmt}}", st["cell"]), Paragraph(str(r.count), st["cell"])])
    wt = Table(wk, colWidths=[50 * mm, 20 * mm], repeatRows=1, hAlign="LEFT")
    wt.setStyle(_table_style())
    story += [KeepTogether([Paragraph("Кількість заяв за тижнями", st["h2"]), Spacer(1, 1)]), wt]

    story.append(PageBreak())
    story.append(Paragraph("Діаграми", st["h2"]))
    # порядок діаграм відповідає пункту 4 завдання
    for key in ("applicants", "inn", "weekly"):
        img = Image(str(charts[key]))
        ratio = img.imageHeight / img.imageWidth
        img.drawWidth, img.drawHeight = width, width * ratio
        story += [KeepTogether([img]), Spacer(1, 5 * mm)]

    story += [NextPageTemplate("landscape"), PageBreak()]
    story.append(Paragraph(f"Повний перелік заяв ({stats.total})", st["h2"]))
    story.append(Paragraph("Відсортовано за датою заявки — від нових до старих.", st["muted"]))
    story.append(Spacer(1, 3 * mm))
    lwidth = lw - 2 * margin
    headers = ["№", "Дата заявки", "Торгова назва", "МНН", "Форма випуску", "Заявник"]
    col_w = [10 * mm, 19 * mm, 42 * mm, 38 * mm]
    col_w += [lwidth - sum(col_w) - 52 * mm, 52 * mm]
    rows = [[Paragraph(h, st["cellh"]) for h in headers]]
    for i, r in enumerate(df.itertuples(), 1):
        rows.append(
            [
                Paragraph(str(i), st["cell"]),
                Paragraph(f"{r.date:{fmt}}", st["cell"]),
                Paragraph(escape(r.trade_name), st["cell"]),
                Paragraph(escape(r.inn), st["cell"]),
                Paragraph(escape(r.form), st["cell"]),
                Paragraph(escape(r.applicant), st["cell"]),
            ]
        )
    full = Table(rows, colWidths=col_w, repeatRows=1)
    full.setStyle(_table_style())
    story.append(full)

    doc.build(story)
    return out_path
