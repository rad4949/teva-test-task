from datetime import date, datetime
from urllib.parse import parse_qs, urlparse

import pytest
import responses

from conftest import (
    FILE_REG_W48,
    PAGE_1,
    PAGE_2,
    calls_to,
    wp_post,
)
from dec_report import scraper


def test_fetch_publications_follows_pagination(mocked_site):
    pubs = scraper.fetch_publications(scraper.make_session(), published_after=date(2026, 5, 14))

    assert [p.post_id for p in pubs] == [p["id"] for p in PAGE_1 + PAGE_2]
    materials = [c for c in mocked_site.calls if "/materials" in c.request.url]
    assert len(materials) == 2
    qs = parse_qs(urlparse(materials[0].request.url).query)
    assert qs["applicant"] == ["41"]
    assert qs["after"] == ["2026-05-14T00:00:00"]
    assert qs["per_page"] == ["100"]


def test_fetch_publications_parses_fields(mocked_site):
    pubs = {p.post_id: p for p in scraper.fetch_publications(scraper.make_session(), date(2026, 5, 1))}

    reg = pubs[10]
    assert reg.title.startswith("Перелік реєстраційних форм")
    assert reg.published == datetime(2026, 11, 30, 15, 59, 54)
    assert (reg.period_start, reg.period_end) == (date(2026, 11, 23), date(2026, 11, 27))
    assert reg.file_url == FILE_REG_W48  # посилання "Детальніше" ігнорується
    assert not reg.is_reregistration

    assert pubs[11].is_reregistration
    assert pubs[14].file_url is None


def test_fetch_publications_sends_user_agent(mocked_site):
    scraper.fetch_publications(scraper.make_session(), date(2026, 5, 1))
    assert "Mozilla" in mocked_site.calls[0].request.headers["User-Agent"]


@responses.activate
def test_missing_category_raises():
    responses.get(f"{scraper.API_URL}/applicant", json=[])
    with pytest.raises(RuntimeError, match="не знайдено"):
        scraper.fetch_publications(scraper.make_session(), date(2026, 5, 1))


@responses.activate
def test_http_error_raises():
    responses.get(f"{scraper.API_URL}/applicant", json=[{"id": 41}])
    responses.get(f"{scraper.API_URL}/materials", status=403)
    with pytest.raises(Exception):
        scraper.fetch_publications(scraper.make_session(), date(2026, 5, 1))


@responses.activate
def test_single_page_without_total_header():
    responses.get(f"{scraper.API_URL}/applicant", json=[{"id": 41}])
    responses.get(f"{scraper.API_URL}/materials", json=[PAGE_1[0]])
    pubs = scraper.fetch_publications(scraper.make_session(), date(2026, 5, 1))
    assert len(pubs) == 1


def test_title_without_period():
    post = wp_post(1, "2026-11-30T10:00:00", "реєстрацію", "x", "y")
    post["title"]["rendered"] = "Оголошення"
    pub = scraper._to_publication(post)
    assert pub.period_start is None and pub.period_end is None


def test_alternative_period_spacing():
    post = wp_post(1, "2026-11-30T10:00:00", "реєстрацію", "02.11.2026", "06.11.2026")
    post["title"]["rendered"] = post["title"]["rendered"].replace("з 02", "з  02").replace("по ", "по ")
    pub = scraper._to_publication(post)
    assert pub.period_end == date(2026, 11, 6)


def test_download_and_cache(mocked_site, tmp_path):
    s = scraper.make_session()
    path = scraper.download(s, FILE_REG_W48, tmp_path)
    assert path.name == "AAA111_applicant-41-23-11-2026.docx"
    assert path.read_bytes()[:2] == b"PK"  # docx = zip

    scraper.download(s, FILE_REG_W48, tmp_path)  # з кешу
    assert calls_to(mocked_site, FILE_REG_W48) == 1

    scraper.download(s, FILE_REG_W48, tmp_path, use_cache=False)
    assert calls_to(mocked_site, FILE_REG_W48) == 2


def test_download_redownloads_empty_cached_file(mocked_site, tmp_path):
    (tmp_path / "AAA111_applicant-41-23-11-2026.docx").write_bytes(b"")
    path = scraper.download(scraper.make_session(), FILE_REG_W48, tmp_path)
    assert path.stat().st_size > 0
    assert calls_to(mocked_site, FILE_REG_W48) == 1


@responses.activate
def test_download_http_error(tmp_path):
    url = f"{scraper.BASE_URL}/files/X/missing.docx"
    responses.get(url, status=404)
    with pytest.raises(Exception):
        scraper.download(scraper.make_session(), url, tmp_path)
    assert not (tmp_path / "X_missing.docx").exists()
