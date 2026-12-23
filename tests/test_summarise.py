from datetime import date

import duckdb

from pipeline import clean, summarise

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
    *,
    mode="subway",
    day=date(2025, 1, 31),
    hour=8,
    minutes=15,
    cause="Air conditioning problem",
    group="Equipment",
    station_id="finch",
    route_id=None,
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
        cause,
        group,
        minutes,
        capped,
    )


def make_con(rows=(), lines=(), spellings=()):
    con = duckdb.connect()
    con.execute(INCIDENTS_DDL)
    con.execute("CREATE TABLE incident_lines (incident_id VARCHAR, line_id VARCHAR)")
    con.execute(
        "CREATE TABLE route_spellings (route_id VARCHAR, spelling VARCHAR, n BIGINT)"
    )
    for row in rows:
        con.execute(
            "INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            list(row),
        )
    for row in lines:
        con.execute("INSERT INTO incident_lines VALUES (?, ?)", list(row))
    for row in spellings:
        con.execute("INSERT INTO route_spellings VALUES (?, ?, ?)", list(row))
    return con


def test_full_months_needs_data_through_last_day():
    full = make_con(
        [
            incident("s1", day=date(2026, 10, 31)),
            incident("s2", day=date(2026, 11, 30)),
        ]
    )
    assert summarise.full_months(full) == ["2026-10", "2026-11"]

    partial = make_con(
        [
            incident("s1", day=date(2026, 10, 31)),
            incident("s2", day=date(2026, 11, 20)),
        ]
    )
    assert summarise.full_months(partial) == ["2026-10"]


def test_partial_latest_month_is_not_full_and_change_uses_previous_month():
    con = make_con(
        [
            incident("s1", day=date(2026, 9, 30), minutes=100),
            incident("s2", day=date(2026, 10, 31), minutes=200),
            incident("s3", day=date(2026, 11, 20), minutes=50),
        ]
    )
    entity = summarise.entity(con, "station", "finch")
    assert entity["monthly"] == [
        {"month": "2026-09", "delays": 1, "minutes": 100, "full": True},
        {"month": "2026-10", "delays": 1, "minutes": 200, "full": True},
        {"month": "2026-11", "delays": 1, "minutes": 50, "full": False},
    ]
    assert entity["change"]["month"] == "2026-10"
    assert entity["change"]["vs_previous"] == {"minutes": 100, "percent": None}
    assert entity["change"]["vs_last_year"] is None


def test_change_percent_null_when_earlier_month_has_fewer_than_10_delays():
    rows = [
        incident(f"sep{i}", day=date(2026, 9, 30), minutes=10) for i in range(9)
    ] + [
        incident(f"oct{i}", day=date(2026, 10, 31), minutes=20) for i in range(15)
    ]
    entity = summarise.entity(make_con(rows), "station", "finch")
    assert entity["change"]["month"] == "2026-10"
    assert entity["change"]["vs_previous"] == {"minutes": 210, "percent": None}


def test_change_percent_and_vs_last_year():
    rows = (
        [incident(f"ly{i}", day=date(2025, 10, 31), minutes=10) for i in range(10)]
        + [incident(f"sep{i}", day=date(2026, 9, 30), minutes=20) for i in range(10)]
        + [incident(f"oct{i}", day=date(2026, 10, 31), minutes=30) for i in range(20)]
    )
    entity = summarise.entity(make_con(rows), "station", "finch")
    assert entity["change"] == {
        "month": "2026-10",
        "vs_previous": {"minutes": 400, "percent": 200.0},
        "vs_last_year": {"minutes": 500, "percent": 500.0},
    }


def test_vs_last_year_null_when_earlier_year_month_is_absent_or_thin():
    rows = [incident(f"oct{i}", day=date(2026, 10, 31), minutes=30) for i in range(20)]
    entity = summarise.entity(make_con(rows), "station", "finch")
    assert entity["change"]["vs_previous"] is None
    assert entity["change"]["vs_last_year"] is None

    rows = [incident("ly", day=date(2025, 10, 31), minutes=30)] + rows
    entity = summarise.entity(make_con(rows), "station", "finch")
    assert entity["change"]["vs_last_year"] == {"minutes": 570, "percent": None}


def test_enough_data_needs_30_delays():
    rows29 = [
        incident(
            f"r{i}",
            day=date(2025, 1, 31),
            hour=8,
            minutes=10,
            station_id="finch",
            place_kind="station",
        )
        for i in range(29)
    ]
    quiet = summarise.entity(make_con(rows29), "station", "finch")
    assert quiet["delays"] == 29
    assert quiet["enough_data"] is False
    assert quiet["heatmap"] is None
    assert quiet["worst_hour"] is None
    assert quiet["causes"] is None

    rows30 = rows29 + [
        incident(
            "r29",
            day=date(2025, 1, 31),
            hour=8,
            minutes=10,
            station_id="finch",
            place_kind="station",
        )
    ]
    loud = summarise.entity(make_con(rows30), "station", "finch")
    assert loud["delays"] == 30
    assert loud["enough_data"] is True
    assert loud["heatmap"][4][8] == 30
    assert loud["worst_hour"] == 8
    assert loud["causes"] == [
        {
            "label": "Air conditioning problem",
            "group": "Equipment",
            "delays": 30,
            "minutes": 300,
        }
    ]


def test_long_delay_is_capped_and_raw_is_kept():
    rows = [
        incident("a", minutes=900, station_id="finch", place_kind="station"),
        incident("b", minutes=0, station_id="finch", place_kind="station"),
        incident("c", minutes=None, station_id="finch", place_kind="station"),
        incident("d", minutes=9, station_id="finch", place_kind="station"),
        incident("e", minutes=10, station_id="finch", place_kind="station"),
    ]
    entity = summarise.entity(make_con(rows), "station", "finch")
    assert entity["incidents"] == 5
    assert entity["delays"] == 2
    assert entity["minutes"] == 300 + 0 + 0 + 9 + 10
    assert entity["minutes_raw"] == 900 + 0 + 0 + 9 + 10


def test_combined_line_counts_on_both_line_pages_and_once_in_city():
    rows = [
        incident(
            "subway:4",
            mode="subway",
            day=date(2025, 1, 31),
            minutes=900,
            station_id="st-george",
            place_kind="station",
        )
    ]
    lines = [("subway:4", "1"), ("subway:4", "2")]
    con = make_con(rows, lines)
    line1 = summarise.entity(con, "line", "1")
    line2 = summarise.entity(con, "line", "2")
    line4 = summarise.entity(con, "line", "4")
    assert line1["incidents"] == 1 and line1["minutes"] == 300
    assert line2["incidents"] == 1 and line2["minutes"] == 300
    assert line4["incidents"] == 0 and line4["minutes"] == 0
    city = summarise.city(con)
    assert city["subway"]["monthly"] == [
        {"month": "2025-01", "delays": 1, "minutes": 300, "full": True}
    ]
    assert city["subway"]["causes"] == [
        {
            "label": "Air conditioning problem",
            "group": "Equipment",
            "delays": 1,
            "minutes": 300,
        }
    ]


def test_station_lines_come_from_a_fixed_list():
    con = make_con([])
    bloor = summarise.entity(con, "station", "bloor-yonge")
    assert bloor["lines"] == ["1", "2"]
    assert bloor["name"] == "Bloor-Yonge"
    assert bloor["former_name"] is None

    rows = [
        incident(
            "a",
            day=date(2025, 1, 31),
            station_id="bloor-yonge",
            place_kind="station",
        )
    ]
    assert summarise.entity(make_con(rows), "station", "bloor-yonge")["lines"] == ["1", "2"]


def test_every_station_has_a_fixed_line_list():
    station_ids = {row.id for row in clean.load_station_rows() if row.kind == "station"}
    assert len(station_ids) == 70
    con = make_con([])
    for station_id in station_ids:
        assert summarise.entity(con, "station", station_id)["lines"], station_id
    assert summarise.entity(con, "station", "st-george")["lines"] == ["1", "2"]
    assert summarise.entity(con, "station", "spadina")["lines"] == ["1", "2"]
    assert summarise.entity(con, "station", "sheppard-yonge")["lines"] == ["1", "4"]
    assert summarise.entity(con, "station", "finch")["lines"] == ["1"]
    assert summarise.entity(con, "station", "kennedy")["lines"] == ["2"]
    assert summarise.entity(con, "station", "don-mills")["lines"] == ["4"]


def test_station_current_and_former_names():
    con = make_con([])
    tmu = summarise.entity(con, "station", "tmu")
    assert (tmu["name"], tmu["former_name"]) == ("TMU", "Dundas")
    cedarvale = summarise.entity(con, "station", "cedarvale")
    assert (cedarvale["name"], cedarvale["former_name"]) == ("Cedarvale", "Eglinton West")
    finch = summarise.entity(con, "station", "finch")
    assert (finch["name"], finch["former_name"]) == ("Finch", None)


def test_city_rankings_keep_subway_and_bus_separate():
    rows = [
        incident(
            "s1", day=date(2025, 1, 31), minutes=50, station_id="finch", place_kind="station"
        ),
        incident(
            "s2",
            day=date(2025, 1, 31),
            minutes=20,
            station_id="bloor-yonge",
            place_kind="station",
        ),
    ]
    for i in range(30):
        rows.append(
            incident(
                f"b{i}",
                mode="bus",
                day=date(2025, 1, 31),
                minutes=40,
                route_id="52",
            )
        )
    for i in range(29):
        rows.append(
            incident(
                f"q{i}",
                mode="bus",
                day=date(2025, 1, 31),
                minutes=300,
                route_id="29",
            )
        )
    con = make_con(rows, spellings=[("52", "52 LAWRENCE WEST", 30), ("29", "29 DUFFERIN", 29)])
    city = summarise.city(con)
    subway = city["subway"]["ranking"]
    bus = city["bus"]["ranking"]
    assert [item["id"] for item in subway] == ["finch", "bloor-yonge"]
    assert all(item["kind"] == "station" for item in subway)
    assert subway[0] == {
        "kind": "station",
        "id": "finch",
        "name": "Finch",
        "minutes": 50,
        "delays": 1,
    }
    assert [item["id"] for item in bus] == ["52"]
    assert bus[0] == {
        "kind": "route",
        "id": "52",
        "name": "52 Lawrence West",
        "minutes": 1200,
        "delays": 30,
    }


def test_city_monthly_and_causes_are_separate_by_mode():
    rows = [
        incident(
            "s", mode="subway", day=date(2025, 1, 31), minutes=15, station_id="finch"
        ),
        incident(
            "b",
            mode="bus",
            day=date(2025, 1, 31),
            minutes=30,
            route_id="52",
            cause="Car body",
        ),
    ]
    con = make_con(rows, spellings=[("52", "52 LAWRENCE WEST", 1)])
    city = summarise.city(con)
    assert city["subway"]["monthly"] == [
        {"month": "2025-01", "delays": 1, "minutes": 15, "full": True}
    ]
    assert city["bus"]["monthly"] == [
        {"month": "2025-01", "delays": 1, "minutes": 30, "full": True}
    ]
    assert [cause["label"] for cause in city["subway"]["causes"]] == [
        "Air conditioning problem"
    ]
    assert [cause["label"] for cause in city["bus"]["causes"]] == ["Car body"]


def test_route_name_is_most_common_spelling_in_title_case():
    spellings = [
        ("52", "52 LAWRENCE WEST", 33),
        ("52", "52 Lawrence West", 2),
        ("29", "29 DUFFERIN", 40),
    ]
    con = make_con([], spellings=spellings)
    entity = summarise.entity(con, "route", "52")
    assert entity["kind"] == "route"
    assert entity["id"] == "52"
    assert entity["name"] == "52 Lawrence West"
    assert entity["former_name"] is None
    assert entity["lines"] == []


def test_cut_off_route_names_use_the_reviewed_full_name():
    con = make_con([], spellings=[("107", "107 YORK UNIVERSITY HE", 148)])
    entity = summarise.entity(con, "route", "107")
    assert entity["name"] == "107 Alness-Chesswood"
    assert entity["former_name"] == "York University Heights"


def test_route_name_keeps_apostrophes_lowercase():
    con = make_con([], spellings=[("201", "201 BLUFFER'S PARK", 5), ("70", "70 O'CONNOR", 5)])
    assert summarise.entity(con, "route", "201")["name"] == "201 Bluffer's Park"
    assert summarise.entity(con, "route", "70")["name"] == "70 O'Connor"


def test_heatmap_worst_hour_and_causes():
    rows = []
    for i in range(15):
        rows.append(
            incident(
                f"a{i}",
                day=date(2025, 1, 6),
                hour=5,
                minutes=10,
                cause="Brakes",
                group="Equipment",
                station_id="finch",
            )
        )
    for i in range(15):
        rows.append(
            incident(
                f"b{i}",
                day=date(2025, 1, 6),
                hour=6,
                minutes=20,
                cause="Air conditioning problem",
                group="Equipment",
                station_id="finch",
            )
        )
    entity = summarise.entity(make_con(rows), "station", "finch")
    assert len(entity["heatmap"]) == 7
    assert all(len(day) == 24 for day in entity["heatmap"])
    assert entity["heatmap"][0][5] == 15
    assert entity["heatmap"][0][6] == 15
    assert entity["heatmap"][1][5] == 0
    assert entity["worst_hour"] == 5
    assert entity["causes"] == [
        {
            "label": "Air conditioning problem",
            "group": "Equipment",
            "delays": 15,
            "minutes": 300,
        },
        {"label": "Brakes", "group": "Equipment", "delays": 15, "minutes": 150},
    ]


def test_causes_are_top_8_by_minutes():
    rows = []
    for c in range(10):
        for i in range(3):
            rows.append(
                incident(
                    f"c{c}-{i}",
                    day=date(2025, 1, 31),
                    minutes=(c + 1) * 10,
                    cause=f"Cause {c}",
                    group="Other",
                    station_id="finch",
                )
            )
    entity = summarise.entity(make_con(rows), "station", "finch")
    assert entity["delays"] == 30
    assert len(entity["causes"]) == 8
    assert [cause["label"] for cause in entity["causes"]] == [
        f"Cause {c}" for c in range(9, 1, -1)
    ]
    assert entity["causes"][0] == {
        "label": "Cause 9",
        "group": "Other",
        "delays": 3,
        "minutes": 300,
    }


def test_entity_has_every_planned_field():
    entity = summarise.entity(make_con([]), "line", "1")
    assert set(entity) == {
        "kind",
        "id",
        "name",
        "former_name",
        "lines",
        "incidents",
        "delays",
        "minutes",
        "minutes_raw",
        "enough_data",
        "heatmap",
        "worst_hour",
        "causes",
        "monthly",
        "change",
    }
    assert entity["kind"] == "line"
    assert entity["id"] == "1"
