import csv
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from functools import cache
from pathlib import Path
from typing import Literal

import duckdb

MODES = ("subway", "bus")
MAPPINGS = Path(__file__).resolve().parent / "mappings"
CAP_MINUTES = 300
MISSING_MINUTES = 999
MISSING_ROUTE = "999"

Kind = Literal["station", "yard", "line", "unknown"]

_INCIDENTS_DDL = """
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
_INCIDENT_LINES_DDL = """
CREATE TABLE incident_lines (
    incident_id VARCHAR,
    line_id VARCHAR
)
"""

_DASH = "-\u2010\u2011\u2012\u2013\u2014"
_BRACKET = re.compile(r"[\(\[]")
_DASH_RE = re.compile(rf"\s*[{re.escape(_DASH)}]\s*")
_END_WORDS = ("STATION", "STN", "YARD", "CARHOUSE", "CAR HOUSE")
_LINE_CODES = {"YU": "1", "YUS": "1", "BD": "2", "SHP": "4"}
_ROUTE_RE = re.compile(r"^0*(\d{1,3})(?![0-9])")


@dataclass(frozen=True)
class Place:
    kind: Kind
    id: str | None
    name: str | None


@dataclass(frozen=True)
class StationRow:
    match_text: str
    kind: Kind
    id: str | None
    name: str
    former_name: str | None


@dataclass(frozen=True)
class CauseRow:
    mode: str
    code: str
    label: str
    group: str


@dataclass
class CleanReport:
    raw_rows: dict[str, int] = field(default_factory=dict)
    duplicates: dict[str, int] = field(default_factory=dict)
    kept: dict[str, int] = field(default_factory=dict)
    missing_minutes: dict[str, int] = field(default_factory=dict)
    unlisted_codes: dict[str, int] = field(default_factory=dict)
    unknown_places: dict[str, int] = field(default_factory=dict)
    unknown_place_names: list[tuple[str, int]] = field(default_factory=list)


def clean_text(raw: str) -> str:
    text = raw.upper()
    text = _BRACKET.split(text, maxsplit=1)[0]
    text = " ".join(text.split())
    for match in _DASH_RE.finditer(text):
        left = text[: match.start()].strip()
        if left.endswith(_END_WORDS):
            text = left
            break
    return text.strip(" -,.*'\u2019")


@cache
def load_station_rows() -> tuple[StationRow, ...]:
    with (MAPPINGS / "stations.csv").open(newline="", encoding="utf-8") as f:
        rows = tuple(
            StationRow(
                match_text=row["match_text"],
                kind=row["kind"],
                id=row["id"] or None,
                name=row["name"],
                former_name=row["former_name"] or None,
            )
            for row in csv.DictReader(f)
        )
    return rows


@cache
def load_cause_rows() -> tuple[CauseRow, ...]:
    with (MAPPINGS / "causes.csv").open(newline="", encoding="utf-8") as f:
        return tuple(
            CauseRow(mode=row["mode"], code=row["code"], label=row["label"], group=row["group"])
            for row in csv.DictReader(f)
        )


@cache
def _place_map() -> dict[str, Place]:
    return {
        row.match_text: Place(kind=row.kind, id=row.id, name=row.name)
        for row in load_station_rows()
    }


@cache
def _cause_map() -> dict[tuple[str, str], CauseRow]:
    return {(row.mode, row.code): row for row in load_cause_rows()}


@cache
def match_place(raw: str) -> Place:
    place = _place_map().get(clean_text(raw))
    if place is None:
        return Place(kind="unknown", id=None, name=None)
    return place


@cache
def match_lines(raw: str) -> tuple[str, ...]:
    result: set[str] = set()
    for token in raw.upper().split("/"):
        line = _LINE_CODES.get(token.strip())
        if line is None:
            return ()
        result.add(line)
    return tuple(sorted(result))


@cache
def match_route(raw: str) -> str | None:
    match = _ROUTE_RE.match(raw.strip())
    if match is None:
        return None
    route = match.group(1)
    if route == MISSING_ROUTE:
        return None
    return route


def _parse_minutes(raw: str | None) -> int | None:
    text = (raw or "").strip()
    if not text:
        return None
    value = int(text)
    if value == MISSING_MINUTES:
        return None
    return value


def _parse_hour(raw: str | None) -> int:
    return int((raw or "").split(":", 1)[0])


def _insert(con: duckdb.DuckDBPyConnection, table: str, rows: list[tuple]) -> None:
    if not rows:
        return
    with duckdb.appender(table, connection=con) as appender:
        appender.append_rows(rows)


def load(raw_dir: Path, con: duckdb.DuckDBPyConnection) -> CleanReport:
    report = CleanReport()
    con.execute("DROP TABLE IF EXISTS incident_lines")
    con.execute("DROP TABLE IF EXISTS incidents")
    con.execute(_INCIDENTS_DDL)
    con.execute(_INCIDENT_LINES_DDL)

    incidents: list[tuple] = []
    incident_lines: list[tuple] = []
    unknown_names: Counter[str] = Counter()
    causes = _cause_map()

    for mode in MODES:
        raw_path = raw_dir / f"{mode}.csv"
        con.execute(
            "CREATE OR REPLACE TEMP TABLE raw AS "
            "SELECT * FROM read_csv_auto(?, header=true, all_varchar=true, strict_mode=false)",
            [str(raw_path)],
        )
        raw_count = con.execute("SELECT count(*) FROM raw").fetchone()[0]
        con.execute(
            "CREATE OR REPLACE TEMP TABLE dedup AS "
            "SELECT * EXCLUDE (_id), MIN(CAST(_id AS BIGINT)) AS first_id "
            "FROM raw GROUP BY ALL"
        )
        rows = con.execute(
            'SELECT first_id, Date, Time, Station, Code, "Min Delay" AS min_delay, Line '
            "FROM dedup ORDER BY first_id"
        ).fetchall()
        con.execute("DROP TABLE raw")
        con.execute("DROP TABLE dedup")

        missing_minutes = 0
        unlisted = 0
        unknown = 0
        for first_id, raw_date, raw_time, station, raw_code, raw_delay, line in rows:
            incident_id = f"{mode}:{first_id}"
            try:
                day = date.fromisoformat((raw_date or "")[:10])
                hour = _parse_hour(raw_time)
                minutes = _parse_minutes(raw_delay)
            except ValueError as exc:
                raise ValueError(f"{mode} row {first_id}: {exc}") from exc
            if minutes is None:
                missing_minutes += 1
                minutes_capped = None
            else:
                minutes_capped = min(minutes, CAP_MINUTES)

            code = (raw_code or "").strip()
            cause = causes.get((mode, code))
            if cause is None:
                unlisted += 1
                cause_label = f"Unlisted code ({code})"
                cause_group = "Unlisted"
            else:
                cause_label = cause.label
                cause_group = cause.group

            place_kind: str | None = None
            station_id: str | None = None
            route_id: str | None = None
            if mode == "subway":
                place = match_place(station or "")
                place_kind = place.kind
                if place.kind == "unknown":
                    unknown += 1
                    unknown_names[clean_text(station or "")] += 1
                elif place.kind == "station":
                    station_id = place.id
                for line_id in match_lines(line or ""):
                    incident_lines.append((incident_id, line_id))
            else:
                route_id = match_route(line or "")

            incidents.append(
                (
                    incident_id,
                    mode,
                    day,
                    day.strftime("%Y-%m"),
                    hour,
                    day.weekday(),
                    place_kind,
                    station_id,
                    route_id,
                    code,
                    cause_label,
                    cause_group,
                    minutes,
                    minutes_capped,
                )
            )

        report.raw_rows[mode] = raw_count
        report.duplicates[mode] = raw_count - len(rows)
        report.kept[mode] = len(rows)
        report.missing_minutes[mode] = missing_minutes
        report.unlisted_codes[mode] = unlisted
        report.unknown_places[mode] = unknown

    report.unknown_place_names = sorted(unknown_names.items(), key=lambda item: (-item[1], item[0]))
    _insert(con, "incidents", incidents)
    _insert(con, "incident_lines", incident_lines)
    return report
