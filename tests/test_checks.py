from dataclasses import replace
from datetime import date

import duckdb
import pytest

from pipeline import checks
from pipeline.checks import DataCheckError
from pipeline.clean import CleanReport

TODAY = date(2026, 1, 1)

DDL = """
CREATE TABLE incidents (
    incident_id VARCHAR,
    mode VARCHAR,
    date DATE,
    month VARCHAR,
    hour INTEGER,
    weekday INTEGER,
    place_kind VARCHAR,
    station_id VARCHAR,
    route_id VARCHAR,
    code VARCHAR,
    cause VARCHAR,
    cause_group VARCHAR,
    minutes INTEGER,
    minutes_capped INTEGER
)
"""


def month_rows(mode, months):
    rows = []
    for month in months:
        day = date(int(month[:4]), int(month[5:]), 1)
        rows.append(
            [
                f"{mode}-{month}",
                mode,
                day,
                month,
                12,
                day.weekday(),
                None,
                None,
                None,
                "EUAC",
                "Air conditioning problem",
                "Equipment",
                5,
                5,
            ]
        )
    return rows


def make_con(rows):
    con = duckdb.connect()
    con.execute(DDL)
    if rows:
        con.executemany("INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    return con


def good_con(months=("2025-01", "2025-02")):
    return make_con(month_rows("subway", months) + month_rows("bus", months))


def good_report(months=("2025-01", "2025-02")):
    kept = len(months) * 10
    return CleanReport(
        raw_rows={"subway": kept, "bus": kept},
        duplicates={"subway": 0, "bus": 0},
        kept={"subway": kept, "bus": kept},
        missing_minutes={"subway": 0, "bus": 0},
        unlisted_codes={"subway": 0, "bus": 0},
        unknown_places={"subway": 0, "bus": 0},
        unknown_place_names=[],
    )


def test_good_data_passes():
    con = good_con()
    checks.run(con, good_report(), None, today=TODAY)


def test_today_equal_to_latest_date_passes():
    con = good_con()
    checks.run(con, good_report(), None, today=date(2025, 2, 1))


def test_previous_data_with_the_same_or_more_rows_passes():
    con = good_con()
    previous = {"months": ["2025-01", "2025-02"], "rows": {"subway": 20, "bus": 20}}
    checks.run(con, good_report(), previous, today=TODAY)


def test_mode_with_no_rows_in_report_fails():
    con = good_con()
    report = replace(good_report(), kept={"subway": 0, "bus": 20})
    with pytest.raises(DataCheckError, match="subway: no rows"):
        checks.run(con, report, None, today=TODAY)


def test_mode_with_no_rows_in_table_fails():
    con = make_con(month_rows("subway", ("2025-01", "2025-02")))
    with pytest.raises(DataCheckError, match="bus: no rows"):
        checks.run(con, good_report(), None, today=TODAY)


def test_missing_month_between_start_and_latest_fails():
    months = ("2025-01", "2025-03")
    con = make_con(month_rows("subway", months) + month_rows("bus", months))
    with pytest.raises(DataCheckError, match="subway: missing months 2025-02"):
        checks.run(con, good_report(months), None, today=TODAY)


def test_missing_first_month_fails():
    months = ("2025-02", "2025-03")
    con = make_con(month_rows("subway", months) + month_rows("bus", months))
    with pytest.raises(DataCheckError, match="missing months 2025-01"):
        checks.run(con, good_report(months), None, today=TODAY)


def test_later_months_are_fine():
    months = ("2025-01", "2025-02", "2025-03", "2025-04")
    con = make_con(month_rows("subway", months) + month_rows("bus", months))
    checks.run(con, good_report(months), None, today=TODAY)


def test_month_from_previous_run_that_is_now_missing_fails():
    con = good_con(("2025-01",))
    previous = {"months": ["2025-01", "2025-02"], "rows": {"subway": 10, "bus": 10}}
    with pytest.raises(DataCheckError, match="2025-02"):
        checks.run(con, good_report(("2025-01",)), previous, today=TODAY)


def test_rows_below_98_percent_of_previous_fails():
    con = good_con()
    previous = {"months": ["2025-01", "2025-02"], "rows": {"subway": 1000, "bus": 1000}}
    report = replace(good_report(), kept={"subway": 979, "bus": 1000})
    with pytest.raises(DataCheckError, match="subway: kept rows 979 below 98% of previous 1000"):
        checks.run(con, report, previous, today=TODAY)


def test_rows_at_98_percent_of_previous_pass():
    con = good_con()
    previous = {"months": ["2025-01", "2025-02"], "rows": {"subway": 1000, "bus": 1000}}
    report = replace(good_report(), kept={"subway": 980, "bus": 980})
    checks.run(con, report, previous, today=TODAY)


def test_unlisted_codes_over_10_percent_fails():
    con = good_con()
    report = replace(good_report(), kept={"subway": 100, "bus": 100}, unlisted_codes={"subway": 11, "bus": 0})
    with pytest.raises(DataCheckError, match="subway: unlisted codes"):
        checks.run(con, report, None, today=TODAY)


def test_unlisted_codes_at_10_percent_pass():
    con = good_con()
    report = replace(good_report(), kept={"subway": 100, "bus": 100}, unlisted_codes={"subway": 10, "bus": 0})
    checks.run(con, report, None, today=TODAY)


def test_bus_unlisted_codes_over_10_percent_fails():
    con = good_con()
    report = replace(good_report(), kept={"subway": 100, "bus": 100}, unlisted_codes={"subway": 0, "bus": 11})
    with pytest.raises(DataCheckError, match="bus: unlisted codes"):
        checks.run(con, report, None, today=TODAY)


def test_unknown_places_over_5_percent_of_subway_fails():
    con = good_con()
    report = replace(
        good_report(), kept={"subway": 100, "bus": 100}, unknown_places={"subway": 6, "bus": 0}
    )
    with pytest.raises(DataCheckError, match="subway: unknown places"):
        checks.run(con, report, None, today=TODAY)


def test_unknown_places_at_5_percent_pass():
    con = good_con()
    report = replace(
        good_report(), kept={"subway": 100, "bus": 100}, unknown_places={"subway": 5, "bus": 0}
    )
    checks.run(con, report, None, today=TODAY)


def test_bus_unknown_places_are_not_checked():
    con = good_con()
    report = replace(
        good_report(), kept={"subway": 100, "bus": 100}, unknown_places={"subway": 0, "bus": 100}
    )
    checks.run(con, report, None, today=TODAY)


def test_negative_delay_fails():
    rows = month_rows("subway", ("2025-01", "2025-02")) + month_rows("bus", ("2025-01", "2025-02"))
    rows[0][12] = -1
    rows[0][13] = -1
    con = make_con(rows)
    with pytest.raises(DataCheckError, match="negative delay"):
        checks.run(con, good_report(), None, today=TODAY)


@pytest.mark.parametrize("hour", [-1, 24, None])
def test_hour_outside_0_to_23_fails(hour):
    rows = month_rows("subway", ("2025-01", "2025-02")) + month_rows("bus", ("2025-01", "2025-02"))
    rows[0][4] = hour
    con = make_con(rows)
    with pytest.raises(DataCheckError, match="hour outside 0 to 23"):
        checks.run(con, good_report(), None, today=TODAY)


@pytest.mark.parametrize("hour", [0, 23])
def test_hours_at_the_edges_pass(hour):
    rows = month_rows("subway", ("2025-01", "2025-02")) + month_rows("bus", ("2025-01", "2025-02"))
    rows[0][4] = hour
    con = make_con(rows)
    checks.run(con, good_report(), None, today=TODAY)


def test_future_date_fails():
    con = good_con()
    with pytest.raises(DataCheckError, match="date in the future"):
        checks.run(con, good_report(), None, today=date(2024, 12, 31))
