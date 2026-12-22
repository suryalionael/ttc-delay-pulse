import argparse
import csv
import hashlib
import json
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

import httpx

from pipeline import config


class FetchError(Exception):
    pass


def validate_csv(path: Path, required: set[str]) -> int:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header is None:
            raise FetchError(f"{path.name}: missing columns {sorted(required)}")
        columns = {name.strip() for name in header}
        missing = required - columns
        if missing:
            raise FetchError(f"{path.name}: missing columns {sorted(missing)}")
        rows = sum(1 for row in reader if row)
    if rows == 0:
        raise FetchError(f"{path.name}: no rows")
    return rows


def _attempts() -> Iterator[int]:
    for attempt in range(config.RETRIES + 1):
        if attempt:
            time.sleep(0.2 * 2 ** (attempt - 1))
        yield attempt


def _request(
    client: httpx.Client, url: str, params: dict[str, str] | None = None
) -> httpx.Response:
    last_error: str | None = None
    for attempt in _attempts():
        try:
            response = client.get(
                url,
                params=params,
                headers={"User-Agent": config.USER_AGENT},
                timeout=config.TIMEOUT_SECONDS,
                follow_redirects=True,
            )
        except httpx.TransportError as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            continue
        if response.status_code >= 500:
            last_error = f"status {response.status_code}"
            continue
        if response.status_code >= 400:
            raise FetchError(f"{url}: status {response.status_code}")
        return response
    raise FetchError(f"{url}: failed after {config.RETRIES} retries ({last_error})")


def last_refreshed(client: httpx.Client) -> dict[str, str]:
    result: dict[str, str] = {}
    for key, package in config.PACKAGES.items():
        url = f"{config.API_BASE}/api/3/action/package_show"
        response = _request(client, url, params={"id": package})
        try:
            payload = response.json()
        except ValueError as exc:
            raise FetchError(f"{package}: response is not JSON") from exc
        if not payload.get("success"):
            raise FetchError(f"{package}: package_show did not succeed")
        refreshed = (payload.get("result") or {}).get("last_refreshed")
        if not isinstance(refreshed, str) or not refreshed:
            raise FetchError(f"{package}: missing last_refreshed")
        result[key] = refreshed
    return result


def _download_file(client: httpx.Client, resource_id: str, destination: Path) -> str:
    url = f"{config.API_BASE}/datastore/dump/{resource_id}"
    last_error: str | None = None
    for attempt in _attempts():
        try:
            with client.stream(
                "GET",
                url,
                headers={"User-Agent": config.USER_AGENT},
                timeout=config.TIMEOUT_SECONDS,
                follow_redirects=True,
            ) as response:
                if response.status_code >= 500:
                    last_error = f"status {response.status_code}"
                    continue
                if response.status_code >= 400:
                    raise FetchError(f"{url}: status {response.status_code}")
                digest = hashlib.sha256()
                with destination.open("wb") as f:
                    for chunk in response.iter_bytes():
                        digest.update(chunk)
                        f.write(chunk)
                return digest.hexdigest()
        except httpx.TransportError as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            continue
    raise FetchError(f"{url}: failed after {config.RETRIES} retries ({last_error})")


def download_all(out: Path, client: httpx.Client) -> None:
    # Read dates first: if the City updates mid-download, the next run will download again.
    refreshed = last_refreshed(client)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out, prefix=".fetch-") as tmp:
        tmp_dir = Path(tmp)
        entries: dict[str, dict[str, object]] = {}
        staged: list[tuple[Path, Path]] = []
        for key, resource_id in config.RESOURCES.items():
            temp_file = tmp_dir / f"{key}.csv"
            sha256 = _download_file(client, resource_id, temp_file)
            try:
                rows = validate_csv(temp_file, config.REQUIRED_COLUMNS[key])
            except FetchError as exc:
                raise FetchError(f"{key}: {exc}") from exc
            entries[key] = {"resource_id": resource_id, "rows": rows, "sha256": sha256}
            staged.append((temp_file, out / f"{key}.csv"))

        sources = {**entries, "last_refreshed": refreshed}
        sources_file = tmp_dir / "sources.json"
        sources_file.write_text(json.dumps(sources, indent=2, sort_keys=True) + "\n")

        for temp_file, final_path in staged:
            temp_file.replace(final_path)
        sources_file.replace(out / "sources.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download TTC delay data from the City of Toronto.")
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    args = parser.parse_args(argv)
    try:
        with httpx.Client() as client:
            download_all(args.out, client)
    except FetchError as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        return 1
    print(f"Downloaded data to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
