import csv
import re
from calendar import monthrange
from datetime import date
from pathlib import Path
from typing import Literal

import duckdb

from pipeline import clean

Kind = Literal["line", "station", "route"]

LINE_NAMES = {
    "1": "Line 1 Yonge-University",
    "2": "Line 2 Bloor-Danforth",
    "4": "Line 4 Sheppard",
}

LINE_1 = (
    "union, king, queen, tmu, college, wellesley, bloor-yonge, rosedale, summerhill, "
    "st-clair, davisville, eglinton, lawrence, york-mills, sheppard-yonge, "
    "north-york-centre, finch, st-andrew, osgoode, st-patrick, queens-park, museum, "
    "st-george, spadina, dupont, st-clair-west, cedarvale, glencairn, lawrence-west, "
    "yorkdale, wilson, sheppard-west, downsview-park, finch-west, york-university, "
    "pioneer-village, highway-407, vaughan-metropolitan-centre"
)
LINE_2 = (
    "kipling, islington, royal-york, old-mill, jane, runnymede, high-park, keele, "
    "dundas-west, lansdowne, dufferin, ossington, christie, bathurst, spadina, "
    "st-george, bay, bloor-yonge, sherbourne, castle-frank, broadview, chester, pape, "
    "donlands, greenwood, coxwell, woodbine, main-street, victoria-park, warden, kennedy"
)
LINE_4 = "sheppard-yonge, bayview, bessarion, leslie, don-mills"


def _station_lines() -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for line_id, text in (("1", LINE_1), ("2", LINE_2), ("4", LINE_4)):
        for station_id in text.split(", "):
            result.setdefault(station_id.strip(), []).append(line_id)
    return {station_id: sorted(lines) for station_id, lines in result.items()}


STATION_LINES = _station_lines()
STATION_INFO = {
    row.id: (row.name, row.former_name)
    for row in clean.load_station_rows()
    if row.kind == "station"
}

_COLUMNS = "i.month, i.weekday, i.hour, i.minutes, i.minutes_capped, i.cause, i.cause_group"


def _shift_month(month: str, delta: int) -> str:
    year, mon = int(month[:4]), int(month[5:7])
    index = year * 12 + (mon - 1) + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _all_months(con: duckdb.DuckDBPyConnection) -> list[str]:
    rows = con.execute("SELECT DISTINCT month FROM incidents ORDER BY month").fetchall()
    return [row[0] for row in rows]


def full_months(con: duckdb.DuckDBPyConnection) -> list[str]:
    rows = con.execute(
        "SELECT month, mode, max(date) FROM incidents GROUP BY month, mode ORDER BY month"
    ).fetchall()
    by_month: dict[str, list[date]] = {}
    for month, _mode, last_date in rows:
        by_month.setdefault(month, []).append(last_date)
    result: list[str] = []
    for month in sorted(by_month):
        year, mon = int(month[:4]), int(month[5:7])
        last_day = date(year, mon, monthrange(year, mon)[1])
        if all(last_date == last_day for last_date in by_month[month]):
            result.append(month)
    return result


def _load_route_names() -> dict[str, tuple[str, str | None]]:
    # The City's file cuts route names at 22 characters; these are the full ones.
    path = Path(__file__).parent / "mappings" / "routes.csv"
    with path.open(encoding="utf-8", newline="") as f:
        return {r["id"]: (r["name"], r["former_name"] or None) for r in csv.DictReader(f)}


ROUTE_NAMES = _load_route_names()


def _title(text: str) -> str:
    # str.title() turns "BLUFFER'S" into "Bluffer'S".
    return re.sub(r"'S\b", "'s", text.strip().title())


def _route_name(con: duckdb.DuckDBPyConnection, route_id: str) -> str:
    if route_id in ROUTE_NAMES:
        return ROUTE_NAMES[route_id][0]
    try:
        row = con.execute(
            "SELECT spelling FROM route_spellings WHERE route_id = ? "
            "ORDER BY n DESC, spelling ASC LIMIT 1",
            [route_id],
        ).fetchone()
    except duckdb.CatalogException:
        row = None
    if row is None:
        return route_id
    return _title(row[0])


def _totals(rows: list[tuple]) -> dict[str, int]:
    incidents = len(rows)
    delays = sum(1 for row in rows if row[3] is not None and row[3] >= 10)
    minutes = sum(row[4] or 0 for row in rows)
    minutes_raw = sum(row[3] or 0 for row in rows)
    return {
        "incidents": incidents,
        "delays": delays,
        "minutes": minutes,
        "minutes_raw": minutes_raw,
    }


def _per_month(rows: list[tuple]) -> dict[str, dict[str, int]]:
    result: dict[str, dict[str, int]] = {}
    for row in rows:
        bucket = result.setdefault(row[0], {"delays": 0, "minutes": 0})
        if row[3] is not None and row[3] >= 10:
            bucket["delays"] += 1
        bucket["minutes"] += row[4] or 0
    return result


def _monthly(
    per_month: dict[str, dict[str, int]], months: list[str], full: set[str]
) -> list[dict]:
    result = []
    for month in months:
        bucket = per_month.get(month, {"delays": 0, "minutes": 0})
        result.append(
            {
                "month": month,
                "delays": bucket["delays"],
                "minutes": bucket["minutes"],
                "full": month in full,
            }
        )
    return result


def _compare(
    current_minutes: int,
    earlier_month: str,
    per_month: dict[str, dict[str, int]],
    months: set[str],
) -> dict | None:
    if earlier_month not in months:
        return None
    earlier = per_month.get(earlier_month, {"delays": 0, "minutes": 0})
    diff = current_minutes - earlier["minutes"]
    percent = None
    if earlier["delays"] >= 10 and earlier["minutes"] > 0:
        percent = round(diff / earlier["minutes"] * 100, 4)
    return {"minutes": diff, "percent": percent}


def _heatmap(rows: list[tuple]) -> list[list[int]]:
    grid = [[0] * 24 for _ in range(7)]
    for row in rows:
        if row[3] is not None and row[3] >= 10:
            grid[row[1]][row[2]] += 1
    return grid


def _worst_hour(heatmap: list[list[int]]) -> int:
    totals = [sum(heatmap[day][hour] for day in range(7)) for hour in range(24)]
    best = 0
    for hour in range(1, 24):
        if totals[hour] > totals[best]:
            best = hour
    return best


def _causes(rows: list[tuple]) -> list[dict]:
    groups: dict[tuple[str, str], dict] = {}
    for row in rows:
        key = (row[5], row[6])
        bucket = groups.setdefault(
            key, {"label": row[5], "group": row[6], "delays": 0, "minutes": 0}
        )
        if row[3] is not None and row[3] >= 10:
            bucket["delays"] += 1
        bucket["minutes"] += row[4] or 0
    return sorted(
        groups.values(),
        key=lambda item: (-item["minutes"], -item["delays"], item["label"], item["group"]),
    )[:8]


def _entity_rows(con: duckdb.DuckDBPyConnection, kind: str, entity_id: str) -> list[tuple]:
    if kind == "line":
        return con.execute(
            f"SELECT {_COLUMNS} FROM incidents i "
            "JOIN incident_lines l ON l.incident_id = i.incident_id "
            "WHERE l.line_id = ?",
            [entity_id],
        ).fetchall()
    if kind == "station":
        return con.execute(
            f"SELECT {_COLUMNS} FROM incidents i WHERE i.mode = 'subway' AND i.station_id = ?",
            [entity_id],
        ).fetchall()
    if kind == "route":
        return con.execute(
            f"SELECT {_COLUMNS} FROM incidents i WHERE i.mode = 'bus' AND i.route_id = ?",
            [entity_id],
        ).fetchall()
    raise ValueError(f"unknown kind {kind!r}")


def entity(con: duckdb.DuckDBPyConnection, kind: Kind, id: str) -> dict:
    if kind == "line":
        if id not in LINE_NAMES:
            raise ValueError(f"unknown line {id!r}")
        name, former_name, lines = LINE_NAMES[id], None, []
    elif kind == "station":
        if id not in STATION_INFO:
            raise ValueError(f"unknown station {id!r}")
        name, former_name = STATION_INFO[id]
        lines = STATION_LINES[id]
    elif kind == "route":
        name = _route_name(con, id)
        former_name, lines = ROUTE_NAMES.get(id, (name, None))[1], []
    else:
        raise ValueError(f"unknown kind {kind!r}")

    rows = _entity_rows(con, kind, id)
    totals = _totals(rows)
    enough = totals["delays"] >= 30
    heatmap = _heatmap(rows) if enough else None
    months = _all_months(con)
    month_set = set(months)
    full = set(full_months(con))
    per_month = _per_month(rows)

    if full:
        latest_full = max(full)
        current = per_month.get(latest_full, {"minutes": 0})["minutes"]
        change = {
            "month": latest_full,
            "vs_previous": _compare(
                current, _shift_month(latest_full, -1), per_month, month_set
            ),
            "vs_last_year": _compare(
                current, _shift_month(latest_full, -12), per_month, month_set
            ),
        }
    else:
        change = {"month": None, "vs_previous": None, "vs_last_year": None}

    return {
        "kind": kind,
        "id": id,
        "name": name,
        "former_name": former_name,
        "lines": lines,
        **totals,
        "enough_data": enough,
        "heatmap": heatmap,
        "worst_hour": _worst_hour(heatmap) if enough else None,
        "causes": _causes(rows) if enough else None,
        "monthly": _monthly(per_month, months, full),
        "change": change,
    }


def _ranking(
    con: duckdb.DuckDBPyConnection,
    entity_kind: str,
    rows: list[tuple],
    months_where_id: int,
    minimum_incidents: int,
) -> list[dict]:
    groups: dict[str, list[tuple]] = {}
    for row in rows:
        entity_id = row[months_where_id]
        if entity_id is None:
            continue
        groups.setdefault(entity_id, []).append(row)
    ranking = []
    for entity_id, items in groups.items():
        if len(items) < minimum_incidents:
            continue
        totals = _totals(items)
        if entity_kind == "station":
            name = STATION_INFO[entity_id][0]
        else:
            name = _route_name(con, entity_id)
        ranking.append(
            {
                "kind": entity_kind,
                "id": entity_id,
                "name": name,
                "minutes": totals["minutes"],
                "delays": totals["delays"],
            }
        )
    ranking.sort(key=lambda item: (-item["minutes"], -item["delays"], item["id"]))
    return ranking[:10]


def city(con: duckdb.DuckDBPyConnection) -> dict:
    months = _all_months(con)
    full = set(full_months(con))
    result: dict[str, dict] = {}
    for mode in ("subway", "bus"):
        rows = con.execute(
            f"SELECT {_COLUMNS}, i.station_id, i.route_id FROM incidents i WHERE i.mode = ?",
            [mode],
        ).fetchall()
        per_month = _per_month(rows)
        if mode == "subway":
            ranking = _ranking(con, "station", rows, 7, 1)
        else:
            ranking = _ranking(con, "route", rows, 8, 30)
        result[mode] = {
            "ranking": ranking,
            "causes": _causes(rows),
            "monthly": _monthly(per_month, months, full),
        }
    return result
