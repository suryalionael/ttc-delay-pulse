import csv
import re
from pathlib import Path

import pytest

from pipeline.clean import (
    clean_text,
    load_cause_rows,
    load_station_rows,
    match_lines,
    match_place,
    match_route,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"
GROUPS = {
    "Operations",
    "Equipment",
    "Track and signals",
    "People and safety",
    "Weather and outside events",
    "Other",
}


def listed_codes() -> set[tuple[str, str]]:
    codes: set[tuple[str, str]] = set()
    for mode in ("subway", "bus"):
        with (FIXTURES / f"{mode}_codes.csv").open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                codes.add((mode, row["CODE"].strip()))
    return codes


def labelled_codes() -> set[tuple[str, str]]:
    return {(row.mode, row.code) for row in load_cause_rows()}


@pytest.mark.parametrize(
    "raw,kind,id_",
    [
        ("BLOOR STATION", "station", "bloor-yonge"),
        ("YONGE BD STATION", "station", "bloor-yonge"),
        ("BLOOR DANFORTH SUBWAY", "line", "2"),
        ("LINE 2 BLOOR DANFORTH", "line", "2"),
        ("SHEPPARD STATION", "station", "sheppard-yonge"),
        ("SHEPPARD WEST STATION", "station", "sheppard-west"),
        ("DUNDAS STATION", "station", "tmu"),
        ("TMU STATION", "station", "tmu"),
        ("DUNDAS WEST STATION", "station", "dundas-west"),
        ("EGLINTON WEST STATION", "station", "cedarvale"),
        ("CEDARVALE YU STATION", "station", "cedarvale"),
        ("EGLINTON STATION", "station", "eglinton"),
        ("ST GEORGE YUS STATION", "station", "st-george"),
        ("FINCH STATION (PLATFOR", "station", "finch"),
        ("KENNEDY BD STATION - P", "station", "kennedy"),
        ("WILSON YARD", "yard", None),
        ("UNION STATION TO KING", "unknown", None),
        ("YORK UNIVERSITY LINE 1", "unknown", None),
        ("SOMETHING NEW", "unknown", None),
    ],
)
def test_match_place(raw, kind, id_):
    place = match_place(raw)
    assert (place.kind, place.id) == (kind, id_)


def test_unknown_places_have_no_name():
    assert match_place("SOMETHING NEW").name is None


def test_yard_and_line_places_are_named():
    assert match_place("WILSON YARD").name == "Wilson Yard"
    assert match_place("LINE 2 BLOOR DANFORTH").name == "Line 2 Bloor-Danforth"


def test_clean_text_drops_bracketed_and_dashed_endings():
    assert clean_text("FINCH STATION (PLATFOR") == "FINCH STATION"
    assert clean_text("KENNEDY BD STATION - P") == "KENNEDY BD STATION"
    assert clean_text("DAVISVILLE YARD**") == "DAVISVILLE YARD"
    assert clean_text("  museum   station' ") == "MUSEUM STATION"
    assert clean_text("BLOOR-YONGE STATION") == "BLOOR-YONGE STATION"


@pytest.mark.parametrize(
    "raw,lines",
    [
        ("YU", ("1",)),
        ("YUS", ("1",)),
        ("BD", ("2",)),
        ("SHP", ("4",)),
        ("YU/BD", ("1", "2")),
        ("YUS/ BD", ("1", "2")),
        ("BD/YU", ("1", "2")),
        ("YU/BD/SHP", ("1", "2", "4")),
        ("", ()),
        ("SRT", ()),
        ("29 DUFFERIN", ()),
        ("YU/SBD", ()),
    ],
)
def test_match_lines(raw, lines):
    assert match_lines(raw) == lines


@pytest.mark.parametrize(
    "raw,route",
    [
        ("52 LAWRENCE WEST", "52"),
        ("29 DUFFERIN", "29"),
        ("102D MARKHAM ROAD", "102"),
        ("09 BELLAMY", "9"),
        ("08", "8"),
        ("600 RAD", "600"),
        ("999", None),
        ("999 RAD", None),
        ("999 - SHUTTLE", None),
        ("9999", None),
        ("9985", None),
        ("LINE 1 SHUTTLE", None),
        ("", None),
    ],
)
def test_match_route(raw, route):
    assert match_route(raw) == route


def test_there_are_70_stations():
    assert len({r.id for r in load_station_rows() if r.kind == "station"}) == 70


def test_station_rows_are_well_formed():
    rows = load_station_rows()
    assert {r.kind for r in rows} == {"station", "yard", "line"}
    assert len({r.match_text for r in rows}) == len(rows)
    for r in rows:
        assert clean_text(r.match_text) == r.match_text
        assert r.name
        if r.kind == "station":
            assert r.id and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", r.id)
        elif r.kind == "yard":
            assert r.id is None
        else:
            assert r.id in {"1", "2", "4"}


def test_only_renamed_stations_have_a_former_name():
    former = {r.id: r.former_name for r in load_station_rows() if r.former_name}
    assert former == {"tmu": "Dundas", "cedarvale": "Eglinton West"}


def test_every_listed_code_has_a_label():
    assert listed_codes() <= labelled_codes()


def test_cause_rows_are_well_formed():
    rows = load_cause_rows()
    keys = [(r.mode, r.code) for r in rows]
    assert len(keys) == len(set(keys))
    assert {r.mode for r in rows} == {"subway", "bus"}
    for r in rows:
        assert r.code and r.code == r.code.strip()
        assert r.label
        assert r.group in GROUPS
