import json
import shutil
from datetime import date
from pathlib import Path

import httpx
import pytest

from pipeline import config
from pipeline.refresh import content_changed, main, needs_update, refresh, write_status

REAL_CLIENT = httpx.Client
FIXTURES = Path(__file__).parent / "fixtures"
DEFAULT_DATES = {
    "subway": "2026-12-20 12:50:59.95892",
    "bus": "2026-12-21 08:00:00.000000",
}
RESOURCE_KEYS = {resource_id: key for key, resource_id in config.RESOURCES.items()}
PACKAGE_KEYS = {package: key for key, package in config.PACKAGES.items()}


@pytest.fixture(autouse=True)
def no_github_output(monkeypatch):
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)


def make_client(dates, *, fail_dump=None, content=None, counts=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/api/3/action/package_show"):
            package = request.url.params["id"]
            key = PACKAGE_KEYS[package]
            return httpx.Response(
                200, json={"success": True, "result": {"last_refreshed": dates[key]}}
            )
        for resource_id, key in RESOURCE_KEYS.items():
            if request.url.path.endswith(resource_id):
                if counts is not None:
                    counts[key] = counts.get(key, 0) + 1
                if key == fail_dump:
                    return httpx.Response(500, text="error")
                body = (content or {}).get(key)
                if body is None:
                    body = (FIXTURES / f"{key}.csv").read_bytes()
                elif isinstance(body, str):
                    body = body.encode("utf-8")
                return httpx.Response(200, content=body)
        return httpx.Response(404)

    return REAL_CLIENT(transport=httpx.MockTransport(handler))


def publish_initial(raw: Path, data: Path, *, dates=None, content=None, today=date(2026, 12, 23)):
    dates = dict(dates or DEFAULT_DATES)
    counts = {}
    with make_client(dates, content=content, counts=counts) as client:
        assert refresh(raw, data, today=today, client=client) is True
    return dates, counts


def snapshot(folder: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def leftover_hidden(folder: Path) -> list[str]:
    return [path.name for path in folder.iterdir() if path.name.startswith(".")]


def test_write_status_writes_exact_content_and_touches_no_other_file(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    other = data / "city.json"
    other.write_text("keep", encoding="utf-8")
    status = data / "status.json"

    write_status(status, date(2026, 12, 23))

    assert status.read_text(encoding="utf-8") == '{\n  "last_checked": "2026-12-23"\n}\n'
    assert json.loads(status.read_text(encoding="utf-8")) == {"last_checked": "2026-12-23"}
    assert other.read_text(encoding="utf-8") == "keep"
    assert sorted(path.name for path in data.iterdir()) == ["city.json", "status.json"]


def test_needs_update_compares_both_dates():
    meta = {"last_refreshed": dict(DEFAULT_DATES)}
    assert needs_update(dict(DEFAULT_DATES), meta) is False
    assert needs_update({**DEFAULT_DATES, "subway": "2026-12-21 00:00:00"}, meta) is True
    assert needs_update({**DEFAULT_DATES, "bus": "2026-12-22 00:00:00"}, meta) is True
    assert needs_update(DEFAULT_DATES, {}) is True
    assert (
        needs_update(
            {"subway": "2026-12-19 00:00:00", "bus": "2026-12-19 00:00:00"}, meta
        )
        is False
    )


def write_tree(root: Path, meta: dict, files: dict[str, str]) -> None:
    root.mkdir(parents=True)
    (root / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def test_content_changed_ignores_meta_dates_and_status(tmp_path):
    meta = {
        "data_to": "2025-02-28",
        "updated_on": "2026-12-21",
        "last_refreshed": dict(DEFAULT_DATES),
        "rows": {"subway": 21, "bus": 12},
    }
    files = {"city.json": '{"subway": {"delays": 5}}', "status.json": '{"last_checked": "a"}'}
    old = tmp_path / "old"
    new = tmp_path / "new"
    write_tree(old, meta, files)
    write_tree(new, meta, files)

    assert content_changed(old, new) is False

    changed_meta = {
        **meta,
        "updated_on": "2026-12-22",
        "last_refreshed": {"subway": "2026-12-22", "bus": "2026-12-22"},
    }
    shutil.rmtree(new)
    write_tree(new, changed_meta, files)
    assert content_changed(old, new) is False

    shutil.rmtree(new)
    write_tree(new, changed_meta, {**files, "status.json": '{"last_checked": "b"}'})
    assert content_changed(old, new) is False

    shutil.rmtree(new)
    write_tree(new, {**changed_meta, "rows": {"subway": 20, "bus": 12}}, files)
    assert content_changed(old, new) is True

    shutil.rmtree(new)
    write_tree(new, changed_meta, {**files, "city.json": '{"subway": {"delays": 6}}'})
    assert content_changed(old, new) is True

    shutil.rmtree(new)
    write_tree(new, changed_meta, {**files, "entities/line-1.json": "{}"})
    assert content_changed(old, new) is True

    shutil.rmtree(new)
    write_tree(new, changed_meta, {"status.json": files["status.json"]})
    assert content_changed(old, new) is True

    assert content_changed(tmp_path / "missing", new) is True


def test_refresh_changed_builds_writes_status_and_github_output(tmp_path, monkeypatch):
    raw = tmp_path / "data" / "raw"
    data = tmp_path / "site" / "src" / "data"
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    dates = dict(DEFAULT_DATES)
    counts = {}

    def make():
        return make_client(dates, counts=counts)

    monkeypatch.setattr("pipeline.refresh.httpx.Client", lambda *args, **kwargs: make())
    code = main(["--raw", str(raw), "--data", str(data), "--today", "2026-12-23"])

    assert code == 0
    meta = json.loads((data / "meta.json").read_text(encoding="utf-8"))
    assert meta["data_to"] == "2025-02-06"
    assert meta["updated_on"] == "2026-12-21"
    assert meta["last_refreshed"] == dates
    assert json.loads((data / "status.json").read_text(encoding="utf-8")) == {
        "last_checked": "2026-12-23"
    }
    assert (data / "entities" / "line-1.json").exists()
    assert output.read_text(encoding="utf-8").splitlines() == [
        "changed=true",
        "month=2025-02",
    ]
    assert counts == {key: 1 for key in config.RESOURCES}
    assert leftover_hidden(data.parent) == []
    assert leftover_hidden(tmp_path / "data") == []


def test_refresh_with_same_dates_only_updates_status(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    data = tmp_path / "data"
    dates, _ = publish_initial(raw, data)
    before = snapshot(data)
    status_before = before.pop("status.json")

    counts = {}
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    with make_client(dates, counts=counts) as client:
        assert refresh(raw, data, today=date(2026, 12, 24), client=client) is False

    after = snapshot(data)
    status_after = after.pop("status.json")
    assert after == before
    assert status_after == b'{\n  "last_checked": "2026-12-24"\n}\n'
    assert status_after != status_before
    assert counts == {}
    assert output.read_text(encoding="utf-8").splitlines() == [
        "changed=false",
        "month=2025-02",
    ]


def test_refresh_same_content_new_dates_updates_only_meta_dates(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    data = tmp_path / "data"
    publish_initial(raw, data)
    before = snapshot(data)
    meta_before = json.loads((data / "meta.json").read_text(encoding="utf-8"))

    moved = {"subway": "2026-12-22 09:00:00", "bus": "2026-12-23 10:00:00"}
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    counts = {}
    with make_client(moved, counts=counts) as client:
        assert refresh(raw, data, today=date(2026, 12, 24), client=client) is False

    after = snapshot(data)
    assert set(counts) == set(config.RESOURCES)
    for name in before:
        if name not in {"meta.json", "status.json"}:
            assert after[name] == before[name], name
    meta_after = json.loads(after["meta.json"])
    assert meta_after["last_refreshed"] == moved
    assert meta_after["updated_on"] == "2026-12-23"
    expected_meta = {
        **meta_before,
        "last_refreshed": moved,
        "updated_on": "2026-12-23",
    }
    assert meta_after == expected_meta
    assert json.loads(after["status.json"]) == {"last_checked": "2026-12-24"}
    assert output.read_text(encoding="utf-8").splitlines()[0] == "changed=false"

    next_counts = {}
    with make_client(moved, counts=next_counts) as client:
        assert refresh(raw, data, today=date(2026, 12, 25), client=client) is False
    assert next_counts == {}
    assert json.loads((data / "meta.json").read_text(encoding="utf-8")) == expected_meta


def test_refresh_changed_content_keeps_status_after_build_swap(tmp_path):
    raw = tmp_path / "raw"
    data = tmp_path / "data"
    publish_initial(raw, data)
    assert (data / "status.json").exists()

    bus = (FIXTURES / "bus.csv").read_text(encoding="utf-8")
    bus += "14,2025-02-04T00:00:00,52 LAWRENCE WEST,18:00,Tuesday,YONGE AND BLOOR,EFB,15,10,N,1234\n"
    moved = {"subway": "2026-12-22 09:00:00", "bus": "2026-12-22 09:00:00"}
    with make_client(moved, content={"bus": bus}) as client:
        assert refresh(raw, data, today=date(2026, 12, 24), client=client) is True

    meta = json.loads((data / "meta.json").read_text(encoding="utf-8"))
    assert meta["rows"]["bus"] == 13
    assert json.loads((data / "status.json").read_text(encoding="utf-8")) == {
        "last_checked": "2026-12-24"
    }
    assert leftover_hidden(data.parent) == []


def test_refresh_force_downloads_when_dates_are_unchanged(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    data = tmp_path / "data"
    dates, _ = publish_initial(raw, data)
    before = snapshot(data)
    counts = {}
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    with make_client(dates, counts=counts) as client:
        assert (
            refresh(raw, data, force=True, today=date(2026, 12, 24), client=client) is False
        )

    assert counts == {key: 1 for key in config.RESOURCES}
    after = snapshot(data)
    assert after["status.json"] == b'{\n  "last_checked": "2026-12-24"\n}\n'
    before.pop("status.json")
    after.pop("status.json")
    assert after == before
    assert output.read_text(encoding="utf-8").splitlines()[0] == "changed=false"


def test_failed_download_exits_nonzero_and_leaves_published_unchanged(
    tmp_path, monkeypatch, capsys
):
    raw = tmp_path / "raw"
    data = tmp_path / "data"
    publish_initial(raw, data)
    before = snapshot(data)
    dates = {"subway": "2026-12-22 09:00:00", "bus": "2026-12-22 09:00:00"}
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr("pipeline.fetch.time.sleep", lambda seconds: None)
    client = make_client(dates, fail_dump="bus")
    monkeypatch.setattr("pipeline.refresh.httpx.Client", lambda *args, **kwargs: client)

    code = main(
        ["--raw", str(raw), "--data", str(data), "--today", "2026-12-24"]
    )

    assert code == 1
    assert snapshot(data) == before
    assert not output.exists()
    assert "failed after" in capsys.readouterr().err
    assert leftover_hidden(data.parent) == []


def test_failed_check_exits_nonzero_and_leaves_published_unchanged(
    tmp_path, monkeypatch, capsys
):
    raw = tmp_path / "raw"
    data = tmp_path / "data"
    publish_initial(raw, data)
    before = snapshot(data)
    dates = {"subway": "2026-12-22 09:00:00", "bus": "2026-12-22 09:00:00"}
    lines = (FIXTURES / "subway.csv").read_text(encoding="utf-8").splitlines()
    broken_subway = "\n".join(lines[:-1]) + "\n"
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    client = make_client(dates, content={"subway": broken_subway})
    monkeypatch.setattr("pipeline.refresh.httpx.Client", lambda *args, **kwargs: client)

    code = main(
        ["--raw", str(raw), "--data", str(data), "--today", "2026-12-24"]
    )

    assert code == 1
    assert snapshot(data) == before
    assert not output.exists()
    err = capsys.readouterr().err
    assert "Refresh failed" in err
    assert "kept rows" in err
    assert leftover_hidden(data.parent) == []
