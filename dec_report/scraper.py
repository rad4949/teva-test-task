"""Отримання переліку тижневих публікацій через WordPress REST API сайту ДЕЦ
та завантаження прикріплених DOCX-файлів."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger(__name__)

BASE_URL = "https://www.dec.gov.ua"
API_URL = f"{BASE_URL}/wp-json/wp/v2"
# Категорія "Перелік заяв про державну реєстрацію лікарських засобів" у таксономії "applicant"
CATEGORY_SLUG = "perelik-zayav-pro-derzhavnu-re-stracziyu-likarskih-zasobiv"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
REQUEST_DELAY = 0.5  # пауза між завантаженнями, с

PERIOD_RE = re.compile(r"з\s*(\d{2}\.\d{2}\.\d{4})\s*по\s*(\d{2}\.\d{2}\.\d{4})")


@dataclass
class Publication:
    post_id: int
    title: str
    published: datetime
    period_start: date | None
    period_end: date | None
    is_reregistration: bool
    file_url: str | None
    link: str


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    retry = Retry(
        total=4,
        backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%d.%m.%Y").date()


def _category_id(session: requests.Session) -> int:
    resp = session.get(f"{API_URL}/applicant", params={"slug": CATEGORY_SLUG}, timeout=30)
    resp.raise_for_status()
    terms = resp.json()
    if not terms:
        raise RuntimeError(f"Категорію '{CATEGORY_SLUG}' не знайдено на сайті")
    return terms[0]["id"]


def _to_publication(post: dict) -> Publication:
    title = BeautifulSoup(post["title"]["rendered"], "html.parser").get_text(" ", strip=True)
    content = BeautifulSoup(post["content"]["rendered"], "html.parser")

    file_url = None
    for a in content.find_all("a", href=True):
        if re.search(r"\.docx?(\?|$)", a["href"], re.I):
            file_url = a["href"]
            break

    start = end = None
    m = PERIOD_RE.search(title)
    if m:
        start, end = _parse_date(m.group(1)), _parse_date(m.group(2))

    return Publication(
        post_id=post["id"],
        title=title,
        published=datetime.fromisoformat(post["date"]),
        period_start=start,
        period_end=end,
        is_reregistration="перереєстрац" in title.lower(),
        file_url=file_url,
        link=post["link"],
    )


def fetch_publications(session: requests.Session, published_after: date) -> list[Publication]:
    cat_id = _category_id(session)
    publications: list[Publication] = []
    page = 1
    while True:
        resp = session.get(
            f"{API_URL}/materials",
            params={
                "applicant": cat_id,
                "after": f"{published_after.isoformat()}T00:00:00",
                "per_page": 100,
                "page": page,
                "orderby": "date",
                "order": "desc",
                "_fields": "id,date,link,title,content",
            },
            timeout=60,
        )
        resp.raise_for_status()
        publications.extend(_to_publication(p) for p in resp.json())
        total_pages = int(resp.headers.get("X-WP-TotalPages", 1))
        if page >= total_pages:
            break
        page += 1
    log.info("Знайдено публікацій: %d", len(publications))
    return publications


def download(session: requests.Session, url: str, dest_dir: Path, use_cache: bool = True) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    # Токен у шляху (/files/<token>/name.docx) робить ім'я унікальним
    parts = url.rstrip("/").split("/")
    dest = dest_dir / f"{parts[-2]}_{parts[-1]}"
    if use_cache and dest.exists() and dest.stat().st_size > 0:
        return dest
    resp = session.get(url, timeout=60)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    time.sleep(REQUEST_DELAY)
    return dest
