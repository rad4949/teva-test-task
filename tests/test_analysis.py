from datetime import date

import pandas as pd
import pytest

from dec_report import analysis


def row(d, name="A", inn="heparin", applicant="X", form="f"):
    return {"date": d, "trade_name": name, "inn": inn, "form": form, "applicant": applicant, "source": "s"}


START, END = date(2026, 11, 1), date(2026, 11, 30)


def test_build_dataframe_filters_sorts_dedupes():
    rows = [
        row(date(2026, 11, 24), "A"),
        row(date(2026, 11, 25), "B"),
        row(date(2026, 11, 10), "C"),
        {**row(date(2026, 11, 10), "C"), "source": "other"},  # дубль з іншого файлу
        row(date(2026, 10, 31), "too old"),
        row(date(2026, 12, 1), "future"),
        row(date(2026, 11, 1), "first day"),
        row(date(2026, 11, 30), "last day"),
    ]
    df = analysis.build_dataframe(rows, START, END)
    assert list(df["trade_name"]) == ["last day", "B", "A", "C", "first day"]
    assert df["date"].is_monotonic_decreasing


def test_build_dataframe_same_date_sorted_by_name():
    df = analysis.build_dataframe([row(date(2026, 11, 5), "Б"), row(date(2026, 11, 5), "А")], START, END)
    assert list(df["trade_name"]) == ["А", "Б"]


def test_build_dataframe_empty():
    assert analysis.build_dataframe([], START, END).empty


@pytest.mark.parametrize(
    "variants",
    [
        [
            'ПрАТ "Фармацевтична фірма "Дарниця", Україна',
            'ПрАТ "Фармацевтична фірма "Дарниця"',
            "Приватне акціонерне товариство «Фармацевтична фірма «Дарниця»",
            'ПРАТ  "ФАРМАЦЕВТИЧНА ФІРМА "ДАРНИЦЯ" , Україна',
        ],
        ['Товариство з обмеженою відповідальністю "Хаілвел"', "ТОВ «Хаілвел», Україна"],
        ["Adamed Pharma S. A., POLAND", "Adamed Pharma S.A."],
        ['ТОВ "КОРПОРАЦІЯ "ЗДОРОВ`Я"', 'ТОВ "КОРПОРАЦІЯ "ЗДОРОВ\'Я"'],
        ["heparin", "Heparin", " HEPARIN "],
    ],
)
def test_norm_key_merges_variants(variants):
    assert len({analysis._norm_key(v) for v in variants}) == 1


def test_norm_key_keeps_different_companies():
    a = 'Товариство з обмеженою відповідальністю "Фармацевтична компанія "Віола"'
    b = 'ПРИВАТНЕ АКЦІОНЕРНЕ ТОВАРИСТВО ФАРМАЦЕВТИЧНА ФАБРИКА "ВІОЛА"'
    assert analysis._norm_key(a) != analysis._norm_key(b)


def test_norm_key_keeps_combination_inn():
    # МНН через кому без країни не обрізається, якщо після коми є цифри
    assert "5" in analysis._norm_key("metformin, sitagliptin 50/1000")


def _stats(rows, data_end=None):
    df = analysis.build_dataframe(rows, START, END)
    return analysis.compute_stats(df, START, END, data_end=data_end)


def test_counts_by_applicant_and_inn():
    st = _stats(
        [
            row(date(2026, 11, 3), "A", "heparin", 'АТ "Фармак", Україна'),
            row(date(2026, 11, 4), "B", "Heparin", 'АТ "Фармак"'),
            row(date(2026, 11, 4), "C", "Heparin", 'АТ "Фармак"'),
            row(date(2026, 11, 5), "D", "ibuprofen", "Acino AG, GERMANY"),
            row(date(2026, 11, 6), "E", "-", "Acino AG, GERMANY"),
            row(date(2026, 11, 6), "F", "", ""),
        ]
    )
    assert st.total == 6
    assert st.by_applicant.to_dict("records") == [
        {"name": 'АТ "Фармак"', "count": 3},  # підпис береться з найчастішого написання
        {"name": "Acino AG, GERMANY", "count": 2},
    ]
    assert st.by_inn.to_dict("records") == [
        {"name": "Heparin", "count": 3},
        {"name": "ibuprofen", "count": 1},
    ]
    assert st.inn_missing == 2
    assert st.applicant_missing == 1


def test_ties_sorted_by_name():
    st = _stats([row(date(2026, 11, 3), applicant="Б"), row(date(2026, 11, 4), applicant="А")])
    assert list(st.by_applicant["name"]) == ["А", "Б"]


def test_weekly_counts_fill_gaps_and_monday_start():
    st = _stats(
        [
            row(date(2026, 11, 2), "A"),  # пн
            row(date(2026, 11, 8), "B"),  # нд того ж тижня
            row(date(2026, 11, 23), "C"),
        ]
    )
    weeks = dict(zip(st.by_week["week_start"], st.by_week["count"], strict=True))
    assert weeks[pd.Timestamp(2026, 11, 2)] == 2
    assert weeks[pd.Timestamp(2026, 11, 9)] == 0  # порожній тиждень
    assert weeks[pd.Timestamp(2026, 11, 23)] == 1
    assert all(ts.day_of_week == 0 for ts in st.by_week["week_start"])
    assert st.by_week["week_start"].min() == pd.Timestamp(2026, 10, 26)  # тиждень, що містить 01.11
    assert st.by_week["count"].sum() == st.total


def test_weekly_capped_by_data_end():
    st = _stats([row(date(2026, 11, 24))], data_end=date(2026, 11, 27))
    assert st.by_week["week_start"].max() == pd.Timestamp(2026, 11, 23)
    assert st.data_end == date(2026, 11, 27)


def test_data_end_not_after_period_end():
    st = _stats([row(date(2026, 11, 24))], data_end=date(2027, 1, 1))
    assert st.data_end == END
    assert st.by_week["week_start"].max() == pd.Timestamp(2026, 11, 30)
