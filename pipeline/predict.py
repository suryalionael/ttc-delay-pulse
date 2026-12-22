from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from typing import Literal

import duckdb
import numpy as np
from scipy import sparse
from sklearn.linear_model import LogisticRegression

from pipeline import summarise

Mode = Literal["subway", "bus"]
Method = Literal["overall", "average", "logistic"]

LINES = ("1", "2", "4")
METHODS = ("overall", "average", "logistic")
HOLDOUT_MONTHS = 6
ELIGIBLE_DELAY_HOURS = 100
AVERAGE_PRIOR = 20.0
CALIBRATION_GROUPS = 10


@dataclass(frozen=True, slots=True)
class HourRow:
    entity_id: str
    date: date
    hour: int
    weekday: int
    delayed: bool


@dataclass(frozen=True)
class Evaluation:
    winner: Method
    brier: dict[str, float]
    calibration: list[dict[str, float | int]]
    train_months: list[str]
    test_months: list[str]


def _placeholders(values: list[str]) -> str:
    return ", ".join("?" for _ in values)


def _month_dates(month: str) -> list[date]:
    year, mon = int(month[:4]), int(month[5:7])
    return [date(year, mon, day) for day in range(1, monthrange(year, mon)[1] + 1)]


def _subway_hours(weekday: int) -> list[int]:
    first = 8 if weekday == 6 else 5
    return [0, 1, *range(first, 24)]


def _day_type(weekday: int) -> str:
    if weekday <= 4:
        return "weekday"
    if weekday == 5:
        return "sat"
    return "sun"


def _delayed_hours(
    con: duckdb.DuckDBPyConnection, mode: str, months: list[str]
) -> set[tuple[str, date, int]]:
    if not months:
        return set()
    marks = _placeholders(months)
    if mode == "subway":
        rows = con.execute(
            "SELECT DISTINCT l.line_id, i.date, i.hour FROM incidents i "
            "JOIN incident_lines l ON l.incident_id = i.incident_id "
            f"WHERE i.mode = 'subway' AND i.month IN ({marks}) AND i.minutes >= 10",
            list(months),
        ).fetchall()
    else:
        rows = con.execute(
            "SELECT DISTINCT i.route_id, i.date, i.hour FROM incidents i "
            f"WHERE i.mode = 'bus' AND i.route_id IS NOT NULL "
            f"AND i.month IN ({marks}) AND i.minutes >= 10",
            list(months),
        ).fetchall()
    return {(entity, day, int(hour)) for entity, day, hour in rows}


def _bus_active(
    con: duckdb.DuckDBPyConnection, active_from: list[str]
) -> tuple[dict[tuple[str, str], set[int]], list[str]]:
    if not active_from:
        return {}, []
    marks = _placeholders(active_from)
    rows = con.execute(
        "SELECT DISTINCT route_id, weekday, hour FROM incidents "
        f"WHERE mode = 'bus' AND route_id IS NOT NULL AND month IN ({marks})",
        list(active_from),
    ).fetchall()
    active: dict[tuple[str, str], set[int]] = {}
    for route_id, weekday, hour in rows:
        active.setdefault((route_id, _day_type(int(weekday))), set()).add(int(hour))
    routes = sorted({route_id for route_id, _ in active})
    return active, routes


def hour_grid(
    con: duckdb.DuckDBPyConnection,
    mode: str,
    months: list[str],
    active_from: list[str],
) -> list[HourRow]:
    if mode not in ("subway", "bus"):
        raise ValueError(f"unknown mode {mode!r}")
    months = sorted(set(months))
    if not months:
        return []
    delayed = _delayed_hours(con, mode, months)
    if mode == "subway":
        entities = sorted(LINES)
        active: dict[tuple[str, str], set[int]] = {}
        routes: list[str] = []
    else:
        active, routes = _bus_active(con, sorted(set(active_from)))
        if not routes:
            return []
        entities = routes
    grid: list[HourRow] = []
    for entity_id in entities:
        for month in months:
            for day in _month_dates(month):
                weekday = day.weekday()
                if mode == "subway":
                    hours = _subway_hours(weekday)
                else:
                    hours = sorted(active.get((entity_id, _day_type(weekday)), ()))
                for hour in hours:
                    grid.append(
                        HourRow(
                            entity_id=entity_id,
                            date=day,
                            hour=hour,
                            weekday=weekday,
                            delayed=(entity_id, day, hour) in delayed,
                        )
                    )
    return grid


def _summarise_grid(rows: list[HourRow]):
    totals: dict[str, list[int]] = {}
    counts: dict[tuple[str, int, int], list[int]] = {}
    service: dict[str, set[tuple[int, int]]] = {}
    for row in rows:
        bucket = totals.setdefault(row.entity_id, [0, 0])
        bucket[0] += 1
        if row.delayed:
            bucket[1] += 1
        key = (row.entity_id, row.weekday, row.hour)
        slot = counts.setdefault(key, [0, 0])
        slot[0] += 1
        if row.delayed:
            slot[1] += 1
        service.setdefault(row.entity_id, set()).add((row.weekday, row.hour))
    total_hours = sum(bucket[0] for bucket in totals.values())
    total_delays = sum(bucket[1] for bucket in totals.values())
    fallback = total_delays / total_hours if total_hours else 0.0
    overall = {
        entity: (bucket[1] / bucket[0] if bucket[0] else fallback)
        for entity, bucket in totals.items()
    }
    eligible = {
        entity
        for entity, bucket in totals.items()
        if bucket[1] >= ELIGIBLE_DELAY_HOURS
    }
    count_tuple = {key: (value[0], value[1]) for key, value in counts.items()}
    return overall, fallback, count_tuple, service, eligible


def _design_matrix(rows: list[HourRow], entities: list[str]):
    n = len(rows)
    entity_index = {entity: i for i, entity in enumerate(entities)}
    base_hour = len(entities)
    base_weekday = base_hour + 24
    n_features = base_weekday + 7
    row_idx = np.repeat(np.arange(n, dtype=np.int32), 3)
    cols = np.empty(3 * n, dtype=np.int32)
    cols[0::3] = np.fromiter(
        (entity_index.get(row.entity_id, -1) for row in rows),
        dtype=np.int32,
        count=n,
    )
    cols[1::3] = np.fromiter(
        (base_hour + row.hour for row in rows), dtype=np.int32, count=n
    )
    cols[2::3] = np.fromiter(
        (base_weekday + row.weekday for row in rows), dtype=np.int32, count=n
    )
    mask = cols >= 0
    data = np.ones(int(mask.sum()), dtype=np.float64)
    return sparse.csr_matrix(
        (data, (row_idx[mask], cols[mask])), shape=(n, n_features)
    )


def _fit_logistic(rows: list[HourRow], entities: list[str]) -> LogisticRegression | None:
    if not rows:
        return None
    target = np.fromiter(
        (1 if row.delayed else 0 for row in rows), dtype=np.int8, count=len(rows)
    )
    if target.min() == target.max():
        return None
    matrix = _design_matrix(rows, entities)
    model = LogisticRegression(random_state=0, max_iter=200)
    model.fit(matrix, target)
    return model


@dataclass
class FittedModel:
    method: str
    overall: dict[str, float]
    fallback: float
    eligible: set[str]
    counts: dict[tuple[str, int, int], tuple[int, int]]
    service: dict[str, set[tuple[int, int]]]
    entities: list[str]
    logistic: LogisticRegression | None

    def overall_for(self, entity_id: str) -> float:
        return self.overall.get(entity_id, self.fallback)

    def predict(self, rows: list[HourRow]) -> list[float]:
        if self.method == "overall":
            return [self.overall_for(row.entity_id) for row in rows]
        if self.method == "average":
            result: list[float] = []
            for row in rows:
                rate = self.overall_for(row.entity_id)
                if row.entity_id not in self.eligible:
                    result.append(rate)
                    continue
                hours, delays = self.counts.get(
                    (row.entity_id, row.weekday, row.hour), (0, 0)
                )
                result.append(
                    (delays + AVERAGE_PRIOR * rate) / (hours + AVERAGE_PRIOR)
                )
            return result
        result = [self.overall_for(row.entity_id) for row in rows]
        if self.logistic is None:
            return result
        index = [
            i for i, row in enumerate(rows) if row.entity_id in self.eligible
        ]
        if not index:
            return result
        matrix = _design_matrix([rows[i] for i in index], self.entities)
        probabilities = self.logistic.predict_proba(matrix)
        column = list(self.logistic.classes_).index(1)
        for i, value in zip(index, probabilities[:, column], strict=True):
            result[i] = float(value)
        return result


def _build_model(method: str, summary, rows: list[HourRow]) -> FittedModel:
    overall, fallback, counts, service, eligible = summary
    entities = sorted({row.entity_id for row in rows})
    logistic = _fit_logistic(rows, entities) if method == "logistic" else None
    return FittedModel(
        method=method,
        overall=overall,
        fallback=fallback,
        eligible=eligible,
        counts=counts,
        service=service,
        entities=entities,
        logistic=logistic,
    )


def fit(
    con: duckdb.DuckDBPyConnection,
    mode: str,
    method: str,
    months: list[str],
) -> FittedModel:
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}")
    months = sorted(set(months))
    rows = hour_grid(con, mode, months, months)
    summary = _summarise_grid(rows)
    return _build_model(method, summary, rows)


def _brier(predictions: list[float], rows: list[HourRow]) -> float:
    if not rows:
        return 0.0
    predicted = np.asarray(predictions, dtype=np.float64)
    actual = np.fromiter(
        (1.0 if row.delayed else 0.0 for row in rows),
        dtype=np.float64,
        count=len(rows),
    )
    diff = predicted - actual
    return float(np.mean(diff * diff))


def _calibration(
    predictions: list[float], rows: list[HourRow]
) -> list[dict[str, float | int]]:
    n = len(rows)
    if n == 0:
        return []
    predicted = np.asarray(predictions, dtype=np.float64)
    actual = np.fromiter(
        (1.0 if row.delayed else 0.0 for row in rows),
        dtype=np.float64,
        count=n,
    )
    order = np.argsort(predicted, kind="stable")
    result: list[dict[str, float | int]] = []
    for group in range(CALIBRATION_GROUPS):
        start = group * n // CALIBRATION_GROUPS
        end = (group + 1) * n // CALIBRATION_GROUPS
        if start == end:
            continue
        index = order[start:end]
        result.append(
            {
                "hours": int(end - start),
                "predicted": round(float(np.mean(predicted[index])), 4),
                "observed": round(float(np.mean(actual[index])), 4),
            }
        )
    return result


def _choose_winner(brier: dict[str, float]) -> Method:
    winner: Method = "overall"
    for method in ("average", "logistic"):
        best = brier[winner]
        score = brier[method]
        if best > 0 and (best - score) / best >= 0.01 - 1e-12:
            winner = method
    return winner


def evaluate(con: duckdb.DuckDBPyConnection, mode: str) -> Evaluation:
    full = summarise.full_months(con)
    test_months = full[-HOLDOUT_MONTHS:]
    train_months = full[:-HOLDOUT_MONTHS]
    train_rows = hour_grid(con, mode, train_months, train_months)
    test_rows = hour_grid(con, mode, test_months, train_months)
    summary = _summarise_grid(train_rows)
    predictions: dict[str, list[float]] = {}
    brier: dict[str, float] = {}
    for method in METHODS:
        model = _build_model(method, summary, train_rows)
        predicted = model.predict(test_rows)
        predictions[method] = predicted
        brier[method] = _brier(predicted, test_rows)
    winner = _choose_winner(brier)
    return Evaluation(
        winner=winner,
        brier={method: round(brier[method], 4) for method in METHODS},
        calibration=_calibration(predictions[winner], test_rows),
        train_months=train_months,
        test_months=test_months,
    )


def publish(
    con: duckdb.DuckDBPyConnection, mode: str, winner: str
) -> dict[str, dict]:
    if winner not in METHODS:
        raise ValueError(f"unknown method {winner!r}")
    full = summarise.full_months(con)
    if not full:
        return {}
    rows = hour_grid(con, mode, full, full)
    if not rows:
        return {}
    summary = _summarise_grid(rows)
    model = _build_model(winner, summary, rows)
    result: dict[str, dict] = {}
    for entity_id in sorted(model.overall):
        overall = round(min(max(model.overall_for(entity_id), 0.0), 1.0), 4)
        by_weekday_hour = None
        if winner != "overall" and entity_id in model.eligible:
            service = model.service.get(entity_id, set())
            probes: list[HourRow] = []
            coords: list[tuple[int, int]] = []
            for weekday in range(7):
                for hour in range(24):
                    if (weekday, hour) in service:
                        probes.append(
                            HourRow(
                                entity_id=entity_id,
                                date=date(2000, 1, 3),
                                hour=hour,
                                weekday=weekday,
                                delayed=False,
                            )
                        )
                        coords.append((weekday, hour))
            values = model.predict(probes)
            table: list[list[float | None]] = [[None] * 24 for _ in range(7)]
            for (weekday, hour), value in zip(coords, values, strict=True):
                table[weekday][hour] = round(min(max(float(value), 0.0), 1.0), 4)
            by_weekday_hour = table
        result[entity_id] = {
            "overall": overall,
            "by_weekday_hour": by_weekday_hour,
        }
    return result
