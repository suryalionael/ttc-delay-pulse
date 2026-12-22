import csv
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from pipeline import clean
from pipeline.build import build, main
from pipeline.checks import DataCheckError

SUBWAY_HEADER = [
    "_id",
    "Date",
    "Time",
    "Day",
    "Station",
    "Code",
    "Min Delay",
    "Min Gap",
    "Bound",
    "Line",
    "Vehicle",
]
BUS_HEADER = [
    "_id",
    "Date",
    "Line",
    "Time",
    "Day",
    "Station",
    "Code",
    "Min Delay",
    "Min Gap",
    "Bound",
    "Vehicle",
]


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def subway_row(_id, day, station, code, minutes, line="YU", time="08:00"):
    return [_id, day, time, "", station, code, str(minutes), "0", "", line, "1"]


def bus_row(_id, day, line, minutes, code="EFB", time="08:00", station="YONGE AND BLOOR"):
    return [_id, f"{day}T00:00:00", line, time, "", station, code, str(minutes), "0", "", "1"]


def default_rows():
    subway = [
        subway_row(1, "2025-01-15", "FINCH STATION", "EUAC", 12),
        subway_row(2, "2025-01-31", "FINCH STATION", "EUAC", 0),
        subway_row(3, "2025-02-10", "BLOOR STATION", "EUAC", 900),
        subway_row(4, "2025-02-28", "TMU STATION", "EUAC", 20),
        subway_row(5, "2025-02-28", "ST GEORGE YUS STATION", "EUAC", 10, line="YU/BD"),
    ]
    jan_dates = [date(2025, 1, 5) + timedelta(days=i) for i in range(14)] + [
        date(2025, 1, 31)
    ]
    feb_dates = [date(2025, 2, 10) + timedelta(days=i) for i in range(16)] + [
        date(2025, 2, 28)
    ]
    dates = jan_dates + feb_dates
    bus = []
    for i, day in enumerate(dates):
        line = "52 LAWRENCE WEST" if i < 27 else "52 LAWRENCE WEST EXPRESS"
        bus.append(bus_row(1001 + i, day.isoformat(), line, 15))
    for i in range(29):
        day = date(2025, 1, 6) + timedelta(days=i)
        bus.append(bus_row(2001 + i, day.isoformat(), "29 DUFFERIN", 10))
    return subway, bus


def write_raw(
    raw: Path,
    *,
    subway_rows=None,
    bus_rows=None,
    refreshed=None,
) -> None:
    if subway_rows is None or bus_rows is None:
        subway_default, bus_default = default_rows()
        subway_rows = subway_default if subway_rows is None else subway_rows
        bus_rows = bus_default if bus_rows is None else bus_rows
    raw.mkdir(parents=True, exist_ok=True)
    write_csv(raw / "subway.csv", SUBWAY_HEADER, subway_rows)
    write_csv(raw / "bus.csv", BUS_HEADER, bus_rows)
    write_csv(
        raw / "subway_codes.csv",
        ["_id", "CODE", "DESCRIPTION"],
        [[1, "EUAC", "AIR CONDITIONING"]],
    )
    write_csv(
        raw / "bus_codes.csv",
        ["_id", "CODE", "DESCRIPTION"],
        [[1, "EFB", "BODY"]],
    )
    refreshed = refreshed or {
        "subway": "2026-12-20 12:50:59.95892",
        "bus": "2026-12-21 08:00:00.000000",
    }
    sources = {
        "subway": {"resource_id": "subway", "rows": len(subway_rows), "sha256": "x"},
        "bus": {"resource_id": "bus", "rows": len(bus_rows), "sha256": "y"},
        "subway_codes": {"resource_id": "sc", "rows": 1, "sha256": "z"},
        "bus_codes": {"resource_id": "bc", "rows": 1, "sha256": "w"},
        "last_refreshed": refreshed,
    }
    (raw / "sources.json").write_text(json.dumps(sources), encoding="utf-8")


def snapshot(folder: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_build_writes_meta_index_city_and_entities(tmp_path):
    raw = tmp_path / "raw"
    out = tmp_path / "out"
    write_raw(raw)

    build(raw, out)

    meta = read_json(out / "meta.json")
    assert meta["data_from"] == "2025-01-05"
    assert meta["data_to"] == "2025-02-28"
    assert meta["latest_full_month"] == "2025-02"
    assert meta["updated_on"] == "2026-12-21"
    assert meta["months"] == ["2025-01", "2025-02"]
    assert meta["rows"] == {"subway": 5, "bus": 61}
    assert meta["last_refreshed"] == {
        "subway": "2026-12-20 12:50:59.95892",
        "bus": "2026-12-21 08:00:00.000000",
    }
    assert meta["quality"] == {
        "raw_rows": {"subway": 5, "bus": 61},
        "duplicates": {"subway": 0, "bus": 0},
        "missing_minutes": {"subway": 0, "bus": 0},
        "unlisted_codes": {"subway": 0, "bus": 0},
        "unknown_places": {"subway": 0, "bus": 0},
    }

    index = read_json(out / "index.json")
    assert all(
        set(item) == {"kind", "id", "name", "former_name", "delays"} for item in index
    )
    by_key = {(item["kind"], item["id"]): item for item in index}
    assert by_key[("station", "finch")] == {
        "kind": "station",
        "id": "finch",
        "name": "Finch",
        "former_name": None,
        "delays": 1,
    }
    assert by_key[("station", "tmu")]["former_name"] == "Dundas"
    assert by_key[("route", "52")]["name"] == "52 Lawrence West"
    assert by_key[("route", "52")]["delays"] == 32
    assert ("line", "1") in by_key
    assert ("route", "29") not in by_key

    city = read_json(out / "city.json")
    assert set(city) == {"subway", "bus"}
    assert [item["id"] for item in city["subway"]["ranking"]] == [
        "bloor-yonge",
        "tmu",
        "finch",
        "st-george",
    ]
    assert all(item["kind"] == "station" for item in city["subway"]["ranking"])
    assert [item["id"] for item in city["bus"]["ranking"]] == ["52"]
    assert all(item["kind"] == "route" for item in city["bus"]["ranking"])
    assert city["bus"]["ranking"][0]["minutes"] == 480
    assert [month["month"] for month in city["subway"]["monthly"]] == [
        "2025-01",
        "2025-02",
    ]

    route = read_json(out / "entities" / "route-52.json")
    assert route["kind"] == "route"
    assert route["name"] == "52 Lawrence West"
    assert route["incidents"] == 32
    assert route["lines"] == []
    station = read_json(out / "entities" / "station-bloor-yonge.json")
    assert station["lines"] == ["1", "2"]
    assert station["minutes"] == 300
    assert station["minutes_raw"] == 900
    assert "odds" not in station
    line = read_json(out / "entities" / "line-1.json")
    assert line["name"] == "Line 1 Yonge-University"
    assert set(line["odds"]) == {"overall", "by_weekday_hour"}
    assert 0 <= line["odds"]["overall"] <= 1
    assert line["odds"]["by_weekday_hour"] is None
    assert route["odds"]["by_weekday_hour"] is None

    model = read_json(out / "model.json")
    assert set(model) == {"subway", "bus"}
    for mode in ("subway", "bus"):
        assert set(model[mode]) == {
            "winner",
            "brier",
            "calibration",
            "train_months",
            "test_months",
        }
        assert model[mode]["winner"] in {"overall", "average", "logistic"}
        assert set(model[mode]["brier"]) == {"overall", "average", "logistic"}


def test_pages_are_three_lines_seventy_stations_and_qualifying_routes(tmp_path):
    raw = tmp_path / "raw"
    out = tmp_path / "out"
    write_raw(raw)

    build(raw, out)

    entity_files = {path.name for path in (out / "entities").glob("*.json")}
    station_ids = {row.id for row in clean.load_station_rows() if row.kind == "station"}
    assert len(station_ids) == 70
    expected = {f"line-{line_id}.json" for line_id in ("1", "2", "4")}
    expected |= {f"station-{station_id}.json" for station_id in station_ids}
    expected |= {"route-52.json"}
    assert entity_files == expected
    assert len(entity_files) == 74
    assert "route-29.json" not in entity_files


def test_build_twice_is_byte_identical(tmp_path):
    raw = tmp_path / "raw"
    out_a = tmp_path / "a" / "out"
    out_b = tmp_path / "b" / "out"
    write_raw(raw)

    build(raw, out_a)
    build(raw, out_b)
    first = snapshot(out_a)
    second = snapshot(out_b)
    assert first == second
    assert len(first) == 78

    build(raw, out_a)
    assert snapshot(out_a) == first
    leftovers = [path.name for path in out_a.parent.iterdir() if path.name.startswith(".")]
    assert leftovers == []


def test_partial_latest_month_is_marked_not_full(tmp_path):
    raw = tmp_path / "raw"
    out = tmp_path / "out"
    write_raw(
        raw,
        subway_rows=[
            subway_row(1, "2025-01-31", "FINCH STATION", "EUAC", 12),
            subway_row(2, "2025-02-10", "FINCH STATION", "EUAC", 20),
        ],
        bus_rows=[
            bus_row(1, "2025-01-31", "52 LAWRENCE WEST", 15),
            bus_row(2, "2025-02-10", "52 LAWRENCE WEST", 15),
        ],
    )

    build(raw, out)

    meta = read_json(out / "meta.json")
    assert meta["latest_full_month"] == "2025-01"
    entity = read_json(out / "entities" / "station-finch.json")
    assert entity["monthly"][-1]["month"] == "2025-02"
    assert entity["monthly"][-1]["full"] is False
    assert entity["change"]["month"] == "2025-01"


def test_failed_check_leaves_existing_output_unchanged(tmp_path, capsys):
    raw = tmp_path / "raw"
    out = tmp_path / "out"
    write_raw(raw)
    build(raw, out)
    before = snapshot(out)

    write_csv(
        raw / "subway.csv",
        [column if column != "Min Delay" else "Delay" for column in SUBWAY_HEADER],
        [subway_row(1, "2025-01-31", "FINCH STATION", "EUAC", 12)],
    )
    with pytest.raises(DataCheckError, match="missing columns"):
        build(raw, out)
    assert snapshot(out) == before

    assert main(["--raw", str(raw), "--out", str(out)]) == 1
    assert "missing columns" in capsys.readouterr().err
    assert snapshot(out) == before
    assert [path.name for path in out.parent.iterdir() if path.name.startswith(".")] == []


def test_month_disappearing_fails_and_keeps_output(tmp_path):
    raw = tmp_path / "raw"
    out = tmp_path / "out"
    write_raw(raw)
    build(raw, out)
    before = snapshot(out)

    write_raw(
        raw,
        subway_rows=[subway_row(1, "2025-01-31", "FINCH STATION", "EUAC", 12)],
        bus_rows=[bus_row(1, "2025-01-31", "52 LAWRENCE WEST", 15)],
    )
    with pytest.raises(DataCheckError):
        build(raw, out)
    assert snapshot(out) == before


def test_cli_writes_output_and_returns_zero(tmp_path, capsys):
    raw = tmp_path / "raw"
    out = tmp_path / "out"
    write_raw(raw)

    assert main(["--raw", str(raw), "--out", str(out)]) == 0
    assert (out / "meta.json").exists()
    assert (out / "entities" / "line-1.json").exists()
    assert capsys.readouterr().err == ""
