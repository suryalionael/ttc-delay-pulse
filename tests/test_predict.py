from calendar import monthrange
from datetime import date

import duckdb

from pipeline import predict

INCIDENTS_DDL = """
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


def incident(
    incident_id,
    day,
    hour=8,
    minutes=15,
    *,
    mode="subway",
    line="1",
    route_id=None,
    station_id="finch",
    place_kind="station",
):
    weekday = day.weekday()
    capped = None if minutes is None else min(minutes, 300)
    if mode == "bus":
        place_kind = None
        station_id = None
    return (
        incident_id,
        mode,
        day,
        day.strftime("%Y-%m"),
        hour,
        weekday,
        place_kind,
        station_id,
        route_id,
        "X",
        "Cause",
        "Group",
        minutes,
        capped,
    )


def make_con(rows=(), lines=()):
    con = duckdb.connect()
    con.execute(INCIDENTS_DDL)
    con.execute("CREATE TABLE incident_lines (incident_id VARCHAR, line_id VARCHAR)")
    for row in rows:
        con.execute(
            "INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            list(row),
        )
    for row in lines:
        con.execute("INSERT INTO incident_lines VALUES (?, ?)", list(row))
    return con


def subway_con(events):
    rows = []
    lines = []
    for i, (day, hour, minutes, line) in enumerate(events):
        incident_id = f"s{i}"
        rows.append(incident(incident_id, day, hour, minutes, line=line))
        lines.append((incident_id, line))
    return make_con(rows, lines)


def service_hours(weekday):
    if weekday == 6:
        return [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 0, 1]
    return [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 0, 1]


def month_dates(month):
    year, mon = int(month[:4]), int(month[5:7])
    return [date(year, mon, day) for day in range(1, monthrange(year, mon)[1] + 1)]


def threshold_con():
    slots = []
    for month in ("2025-01", "2025-02"):
        for day in month_dates(month):
            for hour in service_hours(day.weekday()):
                slots.append((day, hour))
    events = []
    for line, count in (("1", 99), ("2", 100)):
        wanted = [(date(2025, 1, 31), 23), (date(2025, 2, 28), 23)]
        for slot in slots:
            if len(wanted) >= count:
                break
            if slot not in wanted:
                wanted.append(slot)
        for day, hour in wanted:
            events.append((day, hour, 15, line))
    return subway_con(events)


def test_hour_with_no_incident_exists_in_grid_with_delayed_false():
    con = subway_con([(date(2025, 1, 6), 8, 15, "1")])
    grid = predict.hour_grid(con, "subway", ["2025-01"], ["2025-01"])
    keys = {(row.entity_id, row.date, row.hour): row for row in grid}
    assert keys[("1", date(2025, 1, 6), 8)].delayed is True
    assert keys[("1", date(2025, 1, 6), 9)].delayed is False
    assert ("2", date(2025, 1, 6), 8) in keys
    assert keys[("2", date(2025, 1, 6), 8)].delayed is False


def test_two_delays_in_one_hour_give_one_row():
    con = subway_con(
        [
            (date(2025, 1, 6), 8, 10, "1"),
            (date(2025, 1, 6), 8, 25, "1"),
        ]
    )
    grid = predict.hour_grid(con, "subway", ["2025-01"], ["2025-01"])
    matches = [
        row
        for row in grid
        if row.entity_id == "1" and row.date == date(2025, 1, 6) and row.hour == 8
    ]
    assert len(matches) == 1
    assert matches[0].delayed is True


def test_subway_service_hours():
    con = subway_con([])
    grid = predict.hour_grid(con, "subway", ["2025-01"], ["2025-01"])
    keys = {(row.entity_id, row.date, row.hour) for row in grid}
    sunday = date(2025, 1, 5)
    monday = date(2025, 1, 6)
    assert ("1", sunday, 6) not in keys
    assert ("1", sunday, 8) in keys
    assert ("1", sunday, 2) not in keys
    assert ("1", monday, 5) in keys
    assert ("1", monday, 3) not in keys
    line_rows = [row for row in grid if row.entity_id == "1"]
    sunday_rows = [row for row in line_rows if row.date == sunday]
    monday_rows = [row for row in line_rows if row.date == monday]
    assert len(sunday_rows) == 18
    assert len(monday_rows) == 21


def test_bus_active_hours_come_only_from_active_from_months():
    con = make_con(
        [
            incident(
                "b1", date(2025, 1, 6), 8, 15, mode="bus", route_id="52"
            ),
            incident(
                "b2", date(2025, 2, 3), 9, 15, mode="bus", route_id="52"
            ),
        ]
    )
    grid = predict.hour_grid(con, "bus", ["2025-02"], ["2025-01"])
    hours = {(row.date, row.hour) for row in grid if row.entity_id == "52"}
    assert {(date(2025, 2, 3), 8)} <= hours
    assert all(hour == 8 for _day, hour in hours)
    by_key = {(row.date, row.hour): row for row in grid if row.entity_id == "52"}
    assert by_key[(date(2025, 2, 3), 8)].delayed is False
    assert (date(2025, 2, 3), 9) not in by_key
    assert all(
        row.date.weekday() < 5 for row in grid if row.entity_id == "52"
    )


def test_test_months_are_latest_six_full_months_and_never_overlap_training():
    events = []
    for month in ("2025-01", "2025-02", "2025-03", "2025-04", "2025-05",
                  "2025-06", "2025-07", "2025-08", "2025-09", "2025-10"):
        events.append((month_dates(month)[-1], 8, 15, "1"))
    events.append((date(2025, 11, 15), 8, 15, "1"))
    con = subway_con(events)
    evaluation = predict.evaluate(con, "subway")
    assert evaluation.test_months == [
        "2025-05", "2025-06", "2025-07", "2025-08", "2025-09", "2025-10"
    ]
    assert evaluation.train_months == [
        "2025-01", "2025-02", "2025-03", "2025-04"
    ]
    assert not set(evaluation.train_months) & set(evaluation.test_months)


def test_evaluate_returns_brier_calibration_and_months():
    events = []
    for month in ("2025-01", "2025-02", "2025-03", "2025-04",
                  "2025-05", "2025-06", "2025-07", "2025-08"):
        events.append((month_dates(month)[-1], 8, 15, "1"))
    con = subway_con(events)
    evaluation = predict.evaluate(con, "subway")
    assert evaluation.winner in {"overall", "average", "logistic"}
    assert set(evaluation.brier) == {"overall", "average", "logistic"}
    assert all(value >= 0 for value in evaluation.brier.values())
    assert evaluation.train_months == ["2025-01", "2025-02"]
    assert evaluation.test_months == [
        "2025-03", "2025-04", "2025-05", "2025-06", "2025-07", "2025-08"
    ]
    test_grid = predict.hour_grid(
        con, "subway", evaluation.test_months, evaluation.train_months
    )
    calibration = evaluation.calibration
    assert len(calibration) == 10
    assert sum(group["hours"] for group in calibration) == len(test_grid)
    sizes = [group["hours"] for group in calibration]
    assert max(sizes) - min(sizes) <= 1
    predicted = [group["predicted"] for group in calibration]
    assert predicted == sorted(predicted)
    assert all(0 <= group["predicted"] <= 1 for group in calibration)
    assert all(0 <= group["observed"] <= 1 for group in calibration)


def test_changing_test_month_data_does_not_change_trained_predictions():
    train_events = [
        (date(2025, 1, 31), 8, 15, "1"),
        (date(2025, 2, 28), 9, 15, "1"),
        (date(2025, 1, 15), 17, 20, "2"),
    ]
    test_months = ["2025-03", "2025-04", "2025-05", "2025-06", "2025-07", "2025-08"]
    events_a = list(train_events)
    events_b = list(train_events)
    for i, month in enumerate(test_months):
        events_a.append((month_dates(month)[-1], 8, 15, "1"))
        events_a.append((month_dates(month)[-1], 17, 0, "2"))
        events_b.append((month_dates(month)[-1], 12, 30, "1"))
        events_b.append((month_dates(month)[-1], 18, 40, "2"))
        events_b.append((month_dates(month)[-1], 19 + (i % 2), 25, "1"))
    con_a = subway_con(events_a)
    con_b = subway_con(events_b)
    train_months = ["2025-01", "2025-02"]
    probe = predict.hour_grid(con_a, "subway", test_months, train_months)
    for method in ("overall", "average", "logistic"):
        model_a = predict.fit(con_a, "subway", method, train_months)
        model_b = predict.fit(con_b, "subway", method, train_months)
        assert model_a.predict(probe) == model_b.predict(probe)


def test_method_improving_brier_under_one_percent_loses_to_simpler_one():
    under = {"overall": 0.2, "average": 0.199, "logistic": 0.1985}
    assert predict._choose_winner(under) == "overall"
    average_wins = {"overall": 0.2, "average": 0.195, "logistic": 0.1949}
    assert predict._choose_winner(average_wins) == "average"
    logistic_wins = {"overall": 0.2, "average": 0.195, "logistic": 0.19}
    assert predict._choose_winner(logistic_wins) == "logistic"


def test_odds_threshold_is_100_delay_hours_in_training():
    con = threshold_con()
    odds = predict.publish(con, "subway", "average")
    assert set(odds) == {"1", "2", "4"}
    assert odds["1"]["by_weekday_hour"] is None
    assert odds["2"]["by_weekday_hour"] is not None
    table = odds["2"]["by_weekday_hour"]
    assert len(table) == 7
    assert all(len(row) == 24 for row in table)
    assert table[6][6] is None
    assert isinstance(table[0][5], float)
    assert set(odds["1"]) == {"overall", "by_weekday_hour"}


def test_published_chances_are_between_zero_and_one():
    con = threshold_con()
    for winner in ("overall", "average", "logistic"):
        odds = predict.publish(con, "subway", winner)
        for entry in odds.values():
            assert set(entry) == {"overall", "by_weekday_hour"}
            assert 0 <= entry["overall"] <= 1
            assert entry["overall"] == round(entry["overall"], 4)
            table = entry["by_weekday_hour"]
            if table is None:
                continue
            for row in table:
                for value in row:
                    if value is None:
                        continue
                    assert 0 <= value <= 1
                    assert value == round(value, 4)
