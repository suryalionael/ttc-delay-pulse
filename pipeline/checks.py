from datetime import date

import duckdb

from pipeline.clean import CleanReport

MODES = ("subway", "bus")
START_MONTH = "2025-01"
MIN_KEPT_PERCENT = 98
MAX_UNLISTED_PERCENT = 10
MAX_UNKNOWN_SUBWAY_PERCENT = 5


class DataCheckError(Exception):
    pass


def _months_between(start: str, end: str) -> list[str]:
    year, month = int(start[:4]), int(start[5:7])
    end_year, end_month = int(end[:4]), int(end[5:7])
    months = []
    while (year, month) <= (end_year, end_month):
        months.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def run(
    con: duckdb.DuckDBPyConnection,
    report: CleanReport,
    previous: dict | None,
    *,
    today: date | None = None,
) -> None:
    today = today or date.today()
    months_by_mode: dict[str, set[str]] = {}
    for mode in MODES:
        kept = report.kept.get(mode, 0)
        months = {
            month
            for (month,) in con.execute(
                "SELECT DISTINCT month FROM incidents WHERE mode = ?", [mode]
            ).fetchall()
        }
        if kept == 0 or not months:
            raise DataCheckError(f"{mode}: no rows")
        missing = [
            month
            for month in _months_between(START_MONTH, max(months))
            if month not in months
        ]
        if missing:
            raise DataCheckError(f"{mode}: missing months {', '.join(missing)}")
        months_by_mode[mode] = months

    if previous:
        current_months = set().union(*months_by_mode.values())
        gone = sorted(set(previous.get("months", [])) - current_months)
        if gone:
            raise DataCheckError(f"months in previous data are now missing: {', '.join(gone)}")
        for mode in MODES:
            previous_rows = (previous.get("rows") or {}).get(mode)
            if previous_rows:
                kept = report.kept.get(mode, 0)
                if kept * 100 < previous_rows * MIN_KEPT_PERCENT:
                    raise DataCheckError(
                        f"{mode}: kept rows {kept} below {MIN_KEPT_PERCENT}% "
                        f"of previous {previous_rows}"
                    )

    for mode in MODES:
        kept = report.kept[mode]
        unlisted = report.unlisted_codes.get(mode, 0)
        if unlisted * 100 > kept * MAX_UNLISTED_PERCENT:
            raise DataCheckError(
                f"{mode}: unlisted codes {unlisted} of {kept} rows "
                f"over {MAX_UNLISTED_PERCENT}%"
            )

    kept_subway = report.kept["subway"]
    unknown = report.unknown_places.get("subway", 0)
    if unknown * 100 > kept_subway * MAX_UNKNOWN_SUBWAY_PERCENT:
        raise DataCheckError(
            f"subway: unknown places {unknown} of {kept_subway} rows "
            f"over {MAX_UNKNOWN_SUBWAY_PERCENT}%"
        )

    negative = con.execute("SELECT count(*) FROM incidents WHERE minutes < 0").fetchone()[0]
    if negative:
        raise DataCheckError(f"negative delay in {negative} rows")

    bad_hour = con.execute(
        "SELECT count(*) FROM incidents WHERE hour IS NULL OR hour < 0 OR hour > 23"
    ).fetchone()[0]
    if bad_hour:
        raise DataCheckError(f"hour outside 0 to 23 in {bad_hour} rows")

    future = con.execute(
        "SELECT count(*) FROM incidents WHERE date > ?", [today]
    ).fetchone()[0]
    if future:
        raise DataCheckError(f"date in the future: {future} rows after {today.isoformat()}")
