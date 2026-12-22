from datetime import date
from pathlib import Path

import duckdb
import pytest

from pipeline import checks, clean

FIXTURES = Path(__file__).resolve().parent / "fixtures"
INCIDENT_COLUMNS = [
    "incident_id",
    "mode",
    "date",
    "month",
    "hour",
    "weekday",
    "place_kind",
    "station_id",
    "route_id",
    "code",
    "cause",
    "cause_group",
    "minutes",
    "minutes_capped",
]


@pytest.fixture
def con():
    connection = duckdb.connect()
    yield connection
    connection.close()


@pytest.fixture
def report(con):
    return clean.load(FIXTURES, con)


def row(con, incident_id):
    cursor = con.execute("SELECT * FROM incidents WHERE incident_id = ?", [incident_id])
    names = [column[0] for column in cursor.description]
    return dict(zip(names, cursor.fetchone(), strict=True))


def lines(con, incident_id):
    return [
        line for (line,) in con.execute(
            "SELECT line_id FROM incident_lines WHERE incident_id = ? ORDER BY line_id",
            [incident_id],
        ).fetchall()
    ]


def test_tables_have_the_planned_columns(con, report):
    incidents = [r[0] for r in con.execute("DESCRIBE incidents").fetchall()]
    incident_lines = [r[0] for r in con.execute("DESCRIBE incident_lines").fetchall()]
    assert incidents == INCIDENT_COLUMNS
    assert incident_lines == ["incident_id", "line_id"]


def test_counts_match_the_reference_rules(con, report):
    assert report.raw_rows == {"subway": 22, "bus": 13}
    assert report.duplicates == {"subway": 1, "bus": 1}
    assert report.kept == {"subway": 21, "bus": 12}
    counts = dict(
        con.execute("SELECT mode, count(*) FROM incidents GROUP BY mode").fetchall()
    )
    assert counts == {"subway": 21, "bus": 12}


def test_duplicate_rows_are_removed(con, report):
    rows = con.execute(
        "SELECT count(*) FROM incidents WHERE mode = 'subway' AND code = 'EUAC' "
        "AND hour = 6 AND date = DATE '2025-01-01'"
    ).fetchall()
    assert rows == [(1,)]
    assert con.execute(
        "SELECT count(*) FROM incidents WHERE incident_id IN ('subway:1', 'subway:2')"
    ).fetchall() == [(1,)]


def test_zero_minute_rows_are_kept(con, report):
    assert row(con, "subway:3")["minutes"] == 0
    assert row(con, "subway:3")["minutes_capped"] == 0
    assert row(con, "bus:6")["minutes"] == 0


def test_999_minutes_is_missing(con, report):
    bus = row(con, "bus:3")
    assert bus["minutes"] is None
    assert bus["minutes_capped"] is None
    subway = row(con, "subway:22")
    assert subway["minutes"] is None
    assert subway["minutes_capped"] is None
    assert report.missing_minutes == {"subway": 1, "bus": 1}


def test_long_delay_stays_raw_and_is_capped(con, report):
    incident = row(con, "subway:4")
    assert incident["minutes"] == 900
    assert incident["minutes_capped"] == 300


def test_dates_hours_and_weekdays(con, report):
    subway = row(con, "subway:1")
    assert subway["date"] == date(2025, 1, 1)
    assert subway["month"] == "2025-01"
    assert subway["hour"] == 6
    assert subway["weekday"] == 2
    bus = row(con, "bus:1")
    assert bus["date"] == date(2025, 1, 1)
    assert bus["month"] == "2025-01"
    assert bus["hour"] == 6
    assert bus["weekday"] == 2
    assert row(con, "subway:7")["hour"] == 0
    assert row(con, "subway:7")["weekday"] == 0
    assert row(con, "subway:9")["hour"] == 23


def test_combined_line_is_one_incident_on_two_lines(con, report):
    assert con.execute(
        "SELECT count(*) FROM incidents WHERE incident_id = 'subway:4'"
    ).fetchall() == [(1,)]
    assert lines(con, "subway:4") == ["1", "2"]
    assert con.execute(
        "SELECT count(*) FROM incident_lines WHERE incident_id = 'subway:4'"
    ).fetchall() == [(2,)]


def test_lines_come_from_the_line_column_not_the_station(con, report):
    assert row(con, "subway:10")["station_id"] == "bloor-yonge"
    assert lines(con, "subway:10") == ["1"]
    assert lines(con, "subway:11") == ["4"]
    assert con.execute(
        "SELECT count(*) FROM incident_lines WHERE incident_id LIKE 'bus:%'"
    ).fetchall() == [(0,)]


def test_bus_routes_are_the_route_number(con, report):
    first = row(con, "bus:1")
    assert first["route_id"] == "52"
    assert first["place_kind"] is None
    assert first["station_id"] is None
    assert row(con, "bus:7")["route_id"] is None
    assert row(con, "bus:8")["route_id"] == "9"
    assert row(con, "bus:9")["route_id"] == "102"
    assert row(con, "subway:1")["route_id"] is None


def test_unlisted_codes_are_named_not_guessed(con, report):
    incident = row(con, "subway:8")
    assert incident["code"] == "SUL"
    assert incident["cause"] == "Unlisted code (SUL)"
    assert incident["cause_group"] == "Unlisted"
    assert report.unlisted_codes == {"subway": 1, "bus": 1}


def test_same_code_keeps_each_modes_meaning(con, report):
    subway = row(con, "subway:4")
    assert subway["cause"] == "Unsatisfactory vehicle cleanliness"
    assert subway["cause_group"] == "Operations"
    bus = row(con, "bus:11")
    assert bus["code"] == "MUSAN"
    assert bus["cause"] == "Unlisted code (MUSAN)"
    assert bus["cause_group"] == "Unlisted"


def test_listed_codes_use_the_reviewed_labels(con, report):
    subway = row(con, "subway:1")
    assert (subway["cause"], subway["cause_group"]) == ("Air conditioning problem", "Equipment")
    bus = row(con, "bus:1")
    assert (bus["cause"], bus["cause_group"]) == ("Car body", "Equipment")


def test_subway_places(con, report):
    station = row(con, "subway:1")
    assert (station["place_kind"], station["station_id"]) == ("station", "bloor-yonge")
    yard = row(con, "subway:6")
    assert (yard["place_kind"], yard["station_id"]) == ("yard", None)
    whole_line = row(con, "subway:7")
    assert (whole_line["place_kind"], whole_line["station_id"]) == ("line", None)
    unknown = row(con, "subway:5")
    assert (unknown["place_kind"], unknown["station_id"]) == ("unknown", None)
    assert report.unknown_places == {"subway": 1, "bus": 0}
    assert report.unknown_place_names == [("UNION STATION TO KING", 1)]


def test_unknown_place_keeps_its_line(con, report):
    assert lines(con, "subway:5") == ["1"]
    assert report.unknown_places["subway"] == 1


def test_load_can_run_twice_in_one_database(con):
    first = clean.load(FIXTURES, con)
    second = clean.load(FIXTURES, con)
    assert first.kept == second.kept
    assert con.execute("SELECT count(*) FROM incidents").fetchall() == [(33,)]
    assert con.execute("SELECT count(*) FROM incident_lines").fetchall() == [(22,)]


def test_fixture_load_passes_the_checks(con):
    report = clean.load(FIXTURES, con)
    checks.run(con, report, None, today=date(2026, 1, 1))
