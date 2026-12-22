import argparse
import csv
import json
import shutil
import sys
import tempfile
from dataclasses import asdict
from datetime import date
from pathlib import Path

import duckdb

from pipeline import checks, clean, config, predict, summarise
from pipeline.checks import DataCheckError

LINES = ("1", "2", "4")
MIN_ROUTE_INCIDENTS = 30


def _check_header(path: Path, mode: str) -> None:
    required = config.REQUIRED_COLUMNS[mode]
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        header = next(csv.reader(f), None)
    columns = {name.strip() for name in header or []}
    missing = required - columns
    if missing:
        raise DataCheckError(f"{mode}: missing columns {sorted(missing)}")


def _check_headers(raw_dir: Path) -> None:
    for mode in ("subway", "bus"):
        path = raw_dir / f"{mode}.csv"
        if not path.exists():
            raise DataCheckError(f"{mode}: missing file {path.name}")
        _check_header(path, mode)


def _route_spellings(con: duckdb.DuckDBPyConnection, raw_dir: Path) -> None:
    con.execute(
        "CREATE OR REPLACE TEMP TABLE route_spellings AS "
        "SELECT i.route_id AS route_id, trim(r.Line) AS spelling, count(*) AS n "
        "FROM read_csv_auto(?, header=true, all_varchar=true, strict_mode=false) AS r "
        "JOIN incidents AS i ON i.incident_id = 'bus:' || CAST(r._id AS BIGINT) "
        "WHERE i.mode = 'bus' AND i.route_id IS NOT NULL "
        "AND trim(coalesce(r.Line, '')) <> '' "
        "GROUP BY 1, 2",
        [str(raw_dir / "bus.csv")],
    )


def _read_sources(raw_dir: Path) -> dict:
    path = raw_dir / "sources.json"
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _updated_on(sources: dict, data_to: str) -> str:
    refreshed = sources.get("last_refreshed") or {}
    dates = [str(value)[:10] for value in refreshed.values() if value]
    return max(dates) if dates else data_to


def _previous_meta(out_dir: Path) -> dict | None:
    path = out_dir / "meta.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def _write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )


def _route_ids(con: duckdb.DuckDBPyConnection) -> list[str]:
    rows = con.execute(
        "SELECT route_id FROM incidents WHERE mode = 'bus' AND route_id IS NOT NULL "
        "GROUP BY route_id HAVING count(*) >= ?",
        [MIN_ROUTE_INCIDENTS],
    ).fetchall()
    return sorted((row[0] for row in rows), key=int)


def _entity_index(entity: dict) -> dict:
    return {
        "kind": entity["kind"],
        "id": entity["id"],
        "name": entity["name"],
        "former_name": entity["former_name"],
        "delays": entity["delays"],
    }


def _swap_in(tmp_dir: Path, out_dir: Path) -> None:
    backup: Path | None = None
    if out_dir.exists():
        backup = Path(tempfile.mkdtemp(prefix=".old-build-", dir=out_dir.parent))
        backup.rmdir()
        out_dir.rename(backup)
    try:
        tmp_dir.rename(out_dir)
    except OSError:
        if backup is not None and backup.exists():
            backup.rename(out_dir)
        raise
    if backup is not None:
        shutil.rmtree(backup)


def build(raw_dir: Path, out_dir: Path, *, today: date | None = None) -> dict:
    _check_headers(raw_dir)

    con = duckdb.connect()
    try:
        report = clean.load(raw_dir, con)
        checks.run(con, report, _previous_meta(out_dir), today=today)
        _route_spellings(con, raw_dir)

        months = [
            row[0]
            for row in con.execute(
                "SELECT DISTINCT month FROM incidents ORDER BY month"
            ).fetchall()
        ]
        data_from, data_to = con.execute(
            "SELECT min(date), max(date) FROM incidents"
        ).fetchone()
        full = summarise.full_months(con)
        models = {
            mode: predict.evaluate(con, mode) for mode in ("subway", "bus")
        }
        odds = {
            mode: predict.publish(con, mode, models[mode].winner)
            for mode in ("subway", "bus")
        }
        sources = _read_sources(raw_dir)
        last_refreshed = sources.get("last_refreshed") or {}

        meta = {
            "data_from": data_from.isoformat(),
            "data_to": data_to.isoformat(),
            "latest_full_month": full[-1] if full else None,
            "updated_on": _updated_on(sources, data_to.isoformat()),
            "months": months,
            "rows": dict(report.kept),
            "last_refreshed": last_refreshed,
            "quality": {
                "raw_rows": dict(report.raw_rows),
                "duplicates": dict(report.duplicates),
                "missing_minutes": dict(report.missing_minutes),
                "unlisted_codes": dict(report.unlisted_codes),
                "unknown_places": dict(report.unknown_places),
            },
        }

        pages: list[tuple[str, str]] = [("line", line_id) for line_id in LINES]
        pages += [("station", station_id) for station_id in sorted(summarise.STATION_INFO)]
        pages += [("route", route_id) for route_id in _route_ids(con)]

        entities: list[dict] = []
        for kind, entity_id in pages:
            entity = summarise.entity(con, kind, entity_id)
            if kind in ("line", "route"):
                mode = "subway" if kind == "line" else "bus"
                entity["odds"] = odds[mode].get(
                    entity_id, {"overall": 0.0, "by_weekday_hour": None}
                )
            entities.append(entity)

        index = sorted(
            (_entity_index(entity) for entity in entities),
            key=lambda item: (item["kind"], item["id"]),
        )
        city = summarise.city(con)
    finally:
        con.close()

    out_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix=".tmp-build-", dir=out_dir.parent))
    try:
        _write_json(tmp_dir / "meta.json", meta)
        _write_json(tmp_dir / "index.json", index)
        _write_json(tmp_dir / "city.json", city)
        _write_json(
            tmp_dir / "model.json",
            {mode: asdict(models[mode]) for mode in ("subway", "bus")},
        )
        for entity in entities:
            _write_json(
                tmp_dir / "entities" / f"{entity['kind']}-{entity['id']}.json", entity
            )
        _swap_in(tmp_dir, out_dir)
    except BaseException:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise
    return meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline.build")
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        meta = build(args.raw, args.out)
    except DataCheckError as exc:
        print(f"Data check failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"Built {len(meta['months'])} months of data to {args.out} "
        f"(latest full month {meta['latest_full_month']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
