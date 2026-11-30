"""Daily discovery must never approve documents, delete data, or overwrite on errors."""

import json
from datetime import date
from types import SimpleNamespace

from rag.scripts import daily_discovery as daily


def notice(url, digest="sha256:one"):
    data = {
        "source": "incibe",
        "url": url,
        "metadata_hash": digest,
        "title": "Aviso",
        "text": None,
        "reuse_reference": None,
    }
    return SimpleNamespace(to_dict=lambda: data)


def test_compare_reports_additions_and_changes():
    old = [notice("https://example.test/a").to_dict()]
    new = [
        notice("https://example.test/a", "sha256:two").to_dict(),
        notice("https://example.test/b").to_dict(),
    ]
    result = daily.compare(old, new)
    assert result["new_urls"] == ["https://example.test/b"]
    assert result["changed_urls"] == ["https://example.test/a"]
    assert result["not_seen_today"] == []


def test_fail_closed_and_preserve_previous_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(daily, "SOURCES", {"incibe": SimpleNamespace(name="incibe")})
    previous = tmp_path / "previous"
    previous.mkdir()
    existing = [notice("https://example.test/a").to_dict()]
    (previous / "incibe.json").write_text(json.dumps(existing), encoding="utf-8")

    def bad_scraper(source, fetcher, **kwargs):
        return [], {"errors": ["index unavailable"], "unique_recent": 0}

    report = daily.collect(
        output=tmp_path / "result",
        previous_dir=previous,
        limit=10,
        max_pages=5,
        client=object(),
        scraper=bad_scraper,
    )
    assert report["attention_required"] is True
    assert report["sources"][0]["status"] == "failed_or_empty"
    saved = json.loads((tmp_path / "result/snapshots/incibe.json").read_text())
    assert saved == existing
    assert not (tmp_path / "result" / "approvals.json").exists()


def test_success_writes_metadata_candidates_only(tmp_path, monkeypatch):
    monkeypatch.setattr(daily, "SOURCES", {"incibe": SimpleNamespace(name="incibe")})

    def scraper(source, fetcher, **kwargs):
        return [notice("https://example.test/a")], {"errors": [], "unique_recent": 1}

    report = daily.collect(
        output=tmp_path / "result",
        previous_dir=tmp_path / "empty",
        limit=10,
        max_pages=5,
        client=object(),
        scraper=scraper,
        today=date(2026, 11, 30),
    )
    assert report["attention_required"] is False
    assert report["sources"][0]["status"] == "ok"
    data = json.loads((tmp_path / "result/snapshots/incibe.json").read_text())
    assert data[0]["text"] is None
    assert data[0]["reuse_reference"] is None
    assert report["indexing"] == "disabled"


def test_police_requires_explicit_cookie_consent(tmp_path, monkeypatch):
    monkeypatch.setattr(
        daily, "SOURCES", {"policia_nacional": SimpleNamespace(name="policia_nacional")}
    )

    def unexpected(*args, **kwargs):
        raise AssertionError("Should not access the police endpoint without consent")

    report = daily.collect(
        output=tmp_path / "result",
        previous_dir=tmp_path / "empty",
        limit=10,
        max_pages=5,
        client=object(),
        scraper=unexpected,
        accept_police_cookies=False,
    )
    assert report["sources"][0]["status"] == "skipped_needs_cookie_consent"
    assert report["attention_required"] is True
