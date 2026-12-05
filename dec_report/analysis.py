from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

import pandas as pd

from .parser import COLUMNS

LEGAL_FORMS = [
    (r"товариство з обмеженою відповідальністю", "тов"),
    (r"товариство з додатковою відповідальністю", "тдв"),
    (r"приватне акціонерне товариство", "прат"),
    (r"публічне акціонерне товариство", "пат"),
    (r"акціонерне товариство", "ат"),
]
MISSING = {"", "-", "–", "—", "н/д", "n/a"}


def _norm_key(value: str) -> str:
    """Ключ для групування: регістр, лапки, організаційно-правова форма,
    країна в кінці ("..., Україна"), пробіли/пунктуація."""
    v = value.lower().replace("`", "'").replace("’", "'")
    for pattern, short in LEGAL_FORMS:
        v = re.sub(pattern, short, v)
    v = re.sub(r"[«»“”„\"]", " ", v)
    # останній сегмент після коми без цифр і до 3 слів вважаємо країною
    head, sep, tail = v.rpartition(",")
    if sep and head.strip() and not re.search(r"\d", tail) and len(tail.split()) <= 3:
        v = head
    v = re.sub(r"[\s,.;]+", " ", v)
    return v.strip()


def build_dataframe(rows: list[dict], start: date, end: date) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=COLUMNS + ["source"])
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]
    df = df.drop_duplicates(subset=COLUMNS)
    df = df.sort_values(["date", "trade_name"], ascending=[False, True], kind="stable")
    return df.reset_index(drop=True)


def _is_missing(s: pd.Series) -> pd.Series:
    return s.str.strip().str.lower().isin(MISSING)


def _count_by(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Кількість заяв за полем (без порожніх значень);
    для підпису беремо найчастіше написання в межах групи."""
    tmp = df.loc[~_is_missing(df[column]), [column]].copy()
    tmp["key"] = tmp[column].map(_norm_key)
    label = tmp.groupby("key")[column].agg(lambda s: s.value_counts().index[0])
    counts = tmp.groupby("key").size()
    out = pd.DataFrame({"name": label, "count": counts})
    return out.sort_values(["count", "name"], ascending=[False, True]).reset_index(drop=True)


@dataclass
class Stats:
    total: int
    period_start: date
    period_end: date
    by_applicant: pd.DataFrame
    by_inn: pd.DataFrame
    by_week: pd.DataFrame  # columns: week_start, count
    data_end: date  # кінець останнього опублікованого тижневого переліку
    inn_missing: int
    applicant_missing: int


def compute_stats(df: pd.DataFrame, start: date, end: date, data_end: date | None = None) -> Stats:
    """data_end обмежує тижневу динаміку останнім опублікованим періодом,
    щоб ще не опублікований поточний тиждень не виглядав як "0 заяв"."""
    data_end = min(end, data_end or end)
    week_start = df["date"].dt.to_period("W-SUN").dt.start_time
    weekly = week_start.value_counts().sort_index()
    all_weeks = pd.date_range(
        pd.Timestamp(start).to_period("W-SUN").start_time,
        pd.Timestamp(data_end).to_period("W-SUN").start_time,
        freq="W-MON",
    )
    weekly = weekly.reindex(all_weeks, fill_value=0)
    by_week = pd.DataFrame({"week_start": weekly.index, "count": weekly.values})

    return Stats(
        total=len(df),
        period_start=start,
        period_end=end,
        by_applicant=_count_by(df, "applicant"),
        by_inn=_count_by(df, "inn"),
        by_week=by_week,
        data_end=data_end,
        inn_missing=int(_is_missing(df["inn"]).sum()),
        applicant_missing=int(_is_missing(df["applicant"]).sum()),
    )
