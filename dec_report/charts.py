from __future__ import annotations

import re
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ACCENT = "#2a6f97"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",  # кирилиця
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titleweight": "bold",
        "axes.titlesize": 11,
    }
)


ABBR = [
    (r"товариство з обмеженою відповідальністю", "ТОВ"),
    (r"товариство з додатковою відповідальністю", "ТДВ"),
    (r"приватне акціонерне товариство", "ПрАТ"),
    (r"публічне акціонерне товариство", "ПАТ"),
    (r"акціонерне товариство", "АТ"),
]


def _short(text: str, width: int = 48) -> str:
    for pattern, short in ABBR:
        text = re.sub(pattern, short, text, flags=re.I)
    return textwrap.shorten(text, width=width, placeholder="…")


def bar_top(data: pd.DataFrame, title: str, path: Path, top: int = 15) -> Path:
    d = data.head(top).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 0.38 * len(d) + 1.2))
    # числові позиції: однакові скорочені підписи не зливаються в один стовпчик
    pos = range(len(d))
    bars = ax.barh(pos, d["count"], color=ACCENT)
    ax.set_yticks(pos, [_short(n) for n in d["name"]])
    ax.bar_label(bars, padding=3, fontsize=8)
    ax.set_title(title, loc="left")
    ax.set_xlabel("Кількість заяв")
    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.margins(x=0.08)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def weekly_trend(by_week: pd.DataFrame, path: Path, title: str = "Динаміка кількості заяв за тижнями") -> Path:
    fig, ax = plt.subplots(figsize=(9, 3.8))
    x = by_week["week_start"]
    ax.bar(x, by_week["count"], width=5, color=ACCENT, alpha=0.35, label="Заяви за тиждень")
    avg = by_week["count"].rolling(4, min_periods=1).mean()
    ax.plot(x, avg, color=ACCENT, linewidth=2, label="Ковзне середнє (4 тижні)")
    ax.set_title(title, loc="left")
    ax.set_ylabel("Кількість заяв")
    ax.set_xlabel("Тиждень (дата понеділка)")
    ax.yaxis.get_major_locator().set_params(integer=True)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d.%m"))
    ax.set_xticks(x[:: max(1, len(x) // 13)])
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path
