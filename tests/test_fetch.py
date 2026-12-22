import hashlib
import json

import httpx
import pytest

from pipeline import config
from pipeline.fetch import FetchError, download_all, last_refreshed, validate_csv

BASE = "https://ckan0.cf.opendata.inter.prod-toronto.ca"

HEADERS = {
    "subway": "Date,Time,Station,Line,Code,Min Delay,Min Gap,Bound,Vehicle,_id\n",
    "bus": "Date,Time,Station,Line,Code,Min Delay,Min Gap,Bound,Vehicle,_id\n",
    "subway_codes": "CODE,DESCRIPTION\n",
    "bus_codes": "CODE,DESCRIPTION\n",
}

ROWS = {
    "subway": "2025-01-01,08:00,FINCH STATION,YU,SUDP,5,2,N,100,1\n",
    "bus": "2025-01-01T00:00:00,08:00,Main St,25,MFGD,12,3,E,200,2\n",
    "subway_codes": "SUDP,Signal problem\n",
    "bus_codes": "MFGD,Mechanical\n",
}


def test_rejects_html_error_page(tmp_path):
    p = tmp_path / "subway.csv"
    p.write_text("<!doctype html><html>Service unavailable</html>")
    with pytest.raises(FetchError, match="missing columns"):
        validate_csv(p, {"Date", "Station"})


def test_rejects_header_with_no_rows(tmp_path):
    p = tmp_path / "subway.csv"
    p.write_text("Date,Station\n")
    with pytest.raises(FetchError, match="no rows"):
        validate_csv(p, {"Date", "Station"})


def test_counts_rows_and_accepts_byte_order_mark(tmp_path):
    p = tmp_path / "subway.csv"
    p.write_text("\ufeffDate,Station\n2025-01-01,FINCH STATION\n", encoding="utf-8")
    assert validate_csv(p, {"Date", "Station"}) == 1


@pytest.mark.parametrize("broken", list(config.RESOURCES))
@pytest.mark.parametrize("status,body", [(500, "error"), (200, "<html>unavailable</html>")])
def test_failed_download_leaves_old_files(tmp_path, monkeypatch, broken, status, body):
    monkeypatch.setattr("pipeline.fetch.time.sleep", lambda seconds: None)
    out = tmp_path / "raw"
    out.mkdir()
    for name in config.RESOURCES:
        (out / f"{name}.csv").write_text(f"old {name}")

    def handler(request: httpx.Request) -> httpx.Response:
        for name, resource_id in config.RESOURCES.items():
            if request.url.path.endswith(resource_id):
                if name == broken:
                    return httpx.Response(status, text=body)
                return httpx.Response(200, text=HEADERS[name] + ROWS[name])
        return httpx.Response(
            200, json={"success": True, "result": {"last_refreshed": "2026-12-21"}}
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(FetchError):
        download_all(out, client)
    for name in config.RESOURCES:
        assert (out / f"{name}.csv").read_text() == f"old {name}"
    assert sorted(p.name for p in out.iterdir()) == sorted(f"{n}.csv" for n in config.RESOURCES)


def test_reads_refresh_dates_before_downloading(tmp_path):
    """If the City updates mid-download, the older date must be kept so the next run retries."""
    downloads_started = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal downloads_started
        for name, resource_id in config.RESOURCES.items():
            if request.url.path.endswith(resource_id):
                downloads_started = True
                return httpx.Response(200, text=HEADERS[name] + ROWS[name])
        refreshed = "new" if downloads_started else "old"
        return httpx.Response(200, json={"success": True, "result": {"last_refreshed": refreshed}})

    download_all(tmp_path, httpx.Client(transport=httpx.MockTransport(handler)))
    sources = json.loads((tmp_path / "sources.json").read_text())
    assert sources["last_refreshed"] == {"subway": "old", "bus": "old"}


def test_download_all_writes_files_and_sources(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        for name, resource_id in config.RESOURCES.items():
            if request.url.path.endswith(resource_id):
                return httpx.Response(200, text=HEADERS[name] + ROWS[name])
        if request.url.path.endswith("/api/3/action/package_show"):
            package = request.url.params["id"]
            refreshed = "2026-12-21" if package == "ttc-subway-delay-data" else "2026-12-20"
            return httpx.Response(
                200, json={"success": True, "result": {"last_refreshed": refreshed}}
            )
        return httpx.Response(404)

    out = tmp_path / "raw"
    client = httpx.Client(transport=httpx.MockTransport(handler))
    download_all(out, client)

    for name in config.RESOURCES:
        content = (out / f"{name}.csv").read_bytes()
        assert content == (HEADERS[name] + ROWS[name]).encode("utf-8")

    sources = json.loads((out / "sources.json").read_text())
    for name in config.RESOURCES:
        entry = sources[name]
        assert entry["resource_id"] == config.RESOURCES[name]
        assert entry["rows"] == 1
        expected = hashlib.sha256((out / f"{name}.csv").read_bytes()).hexdigest()
        assert entry["sha256"] == expected
    assert sources["last_refreshed"] == {"subway": "2026-12-21", "bus": "2026-12-20"}


def test_last_refreshed():
    def handler(request: httpx.Request) -> httpx.Response:
        package = request.url.params["id"]
        refreshed = "2026-12-21" if package == "ttc-subway-delay-data" else "2026-12-20"
        return httpx.Response(
            200, json={"success": True, "result": {"last_refreshed": refreshed}}
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert last_refreshed(client) == {"subway": "2026-12-21", "bus": "2026-12-20"}
