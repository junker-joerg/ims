"""Private archive: exact bytes, fresh app, no recalculation, atomic failure."""
import json
from hashlib import sha256
import sqlite3

import pytest
from starlette.testclient import TestClient

from ims.api import market, market_result_store as archive
from ims.market.presets import CASES, workshop_case


def source_bytes():
    return (json.dumps(workshop_case(next(iter(CASES)), 5, 2), ensure_ascii=False, indent=2) + "\n").encode()


def test_default_does_not_save(monkeypatch, tmp_path):
    path = tmp_path / "market.sqlite3"
    monkeypatch.setenv("IMS_MARKET_RESULT_DB", str(path))
    with TestClient(market.create_market_app()) as client:
        ordinary = client.post("/calculate", content=source_bytes())
        assert ordinary.status_code == 200 and "x-ims-saved-result" not in ordinary.headers
        invalid = client.post("/calculate", content=b"{", headers={"X-IMS-Save-Result": "1"})
        assert invalid.status_code == 422
    assert not path.exists()
    monkeypatch.delenv("IMS_MARKET_RESULT_DB")
    with TestClient(market.create_market_app()) as client:
        assert client.post("/calculate", content=source_bytes(), headers={"X-IMS-Save-Result": "1"}).status_code == 404


def test_reopen_same_bytes_without_recalculation(monkeypatch, tmp_path):
    path = tmp_path / "market.sqlite3"
    monkeypatch.setenv("IMS_MARKET_RESULT_DB", str(path))
    source = source_bytes()
    with TestClient(market.create_market_app()) as client:
        baseline = client.post("/calculate", content=source)
        assert baseline.status_code == 200
        saved = client.post("/calculate", content=source, headers={"X-IMS-Save-Result": "1"})
        assert saved.content == baseline.content
        assert saved.headers["etag"] == baseline.headers["etag"]
        run_id = saved.headers["x-ims-saved-result"]
        assert set(saved.json()["sides"]) == {"baseline", "variant"}
        assert client.post("/calculate", content=source, headers={"X-IMS-Save-Result": "1"}).headers["x-ims-saved-result"] == run_id

    def explode(*args, **kwargs):
        pytest.fail("Archive lookup must not calculate again")

    for name in ("calculate", "reference_calculate", "shock_calculate"):
        monkeypatch.setattr(market, name, explode)
    with TestClient(market.create_market_app()) as client:
        opened = client.get("/results/" + run_id)
        opened_source = client.get("/results/" + run_id + "/source.json")
        assert opened.status_code == opened_source.status_code == 200
        assert opened.content == saved.content
        assert opened.headers["etag"] == saved.headers["etag"]
        assert opened.headers["x-ims-archive-schema"] == archive.SCHEMA
        assert opened_source.content == source
        assert opened_source.headers["etag"] == '"' + sha256(source).hexdigest() + '"'
        assert client.get("/results/" + "f" * 64).status_code == 404
        assert client.get("/results/not-a-digest").status_code == 404
        with sqlite3.connect(path) as db:
            db.execute("UPDATE market_runs SET wire = ?", (b"{}",))
        assert client.get("/results/" + run_id).status_code == 503
        assert client.get("/results/" + run_id + "/source.json").status_code == 503


def test_abort_rolls_back_entire_insert(tmp_path):
    path = tmp_path / "market.sqlite3"
    first = archive.SavedResult("test", "i1", "r1", "a" * 64, b'{"a":1}', b'{"b":2}')
    second = archive.SavedResult("test", "i1", "r1", "b" * 64, b'{"a":2}', b'{"b":3}')
    archive.save(path, first)
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TRIGGER reject_insert AFTER INSERT ON market_runs
                      BEGIN SELECT RAISE(FAIL, 'injected database error'); END""")
    with pytest.raises(archive.ArchiveError):
        archive.save(path, second)
    assert archive.load(path, second.run_id) is None
    assert archive.load(path, first.run_id) == first
