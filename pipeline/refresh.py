import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from pipeline import build, fetch
from pipeline.checks import DataCheckError
from pipeline.fetch import FetchError

TORONTO = ZoneInfo("America/Toronto")
IGNORED_META_KEYS = {"updated_on", "last_refreshed"}
IGNORED_FILES = {"status.json"}


def needs_update(remote: dict[str, str], meta: dict) -> bool:
    previous = meta.get("last_refreshed") if isinstance(meta, dict) else None
    if not isinstance(previous, dict):
        return True
    for key, value in remote.items():
        old = previous.get(key)
        if not isinstance(old, str) or value > old:
            return True
    return False


def _meta_without_dates(path: Path) -> dict | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    return {key: value for key, value in payload.items() if key not in IGNORED_META_KEYS}


def _files(root: Path) -> dict[Path, Path]:
    if not root.exists():
        return {}
    return {
        path.relative_to(root): path
        for path in root.rglob("*")
        if path.is_file() and path.relative_to(root).as_posix() not in IGNORED_FILES
    }


def content_changed(old: Path, new: Path) -> bool:
    if not old.exists():
        return True
    old_files = _files(old)
    new_files = _files(new)
    if set(old_files) != set(new_files):
        return True
    for relative in sorted(old_files):
        old_path = old_files[relative]
        new_path = new_files[relative]
        if relative == Path("meta.json"):
            old_meta = _meta_without_dates(old_path)
            new_meta = _meta_without_dates(new_path)
            if old_meta is None or new_meta is None:
                if old_path.read_bytes() != new_path.read_bytes():
                    return True
            elif old_meta != new_meta:
                return True
        elif old_path.read_bytes() != new_path.read_bytes():
            return True
    return False


def write_status(path: Path, checked_on: date) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"last_checked": checked_on.isoformat()}
    path.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def _read_meta(data_dir: Path) -> dict:
    path = data_dir / "meta.json"
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _month(meta: dict, today: date) -> str:
    for key in ("data_to", "updated_on"):
        value = meta.get(key)
        if isinstance(value, str) and len(value) >= 7:
            return value[:7]
    return today.strftime("%Y-%m")


def _write_github_output(changed: bool, month: str) -> None:
    output = os.environ.get("GITHUB_OUTPUT")
    if not output:
        return
    with Path(output).open("a", encoding="utf-8") as f:
        f.write(f"changed={'true' if changed else 'false'}\n")
        f.write(f"month={month}\n")


def _swap_dir(new_dir: Path, target: Path) -> None:
    backup: Path | None = None
    if target.exists():
        backup = Path(tempfile.mkdtemp(prefix=f".{target.name}-old-", dir=target.parent))
        backup.rmdir()
        target.rename(backup)
    try:
        new_dir.rename(target)
    except BaseException:
        if backup is not None and backup.exists() and not target.exists():
            backup.rename(target)
        raise
    if backup is not None:
        shutil.rmtree(backup, ignore_errors=True)


def refresh(
    raw_dir: Path,
    data_dir: Path,
    *,
    force: bool = False,
    today: date | None = None,
    client: httpx.Client | None = None,
) -> bool:
    if today is None:
        today = datetime.now(TORONTO).date()
    if client is None:
        with httpx.Client() as owned:
            return refresh(raw_dir, data_dir, force=force, today=today, client=owned)

    remote = fetch.last_refreshed(client)
    previous_meta = _read_meta(data_dir)
    if not force and not needs_update(remote, previous_meta):
        _write_github_output(False, _month(previous_meta, today))
        write_status(data_dir / "status.json", today)
        return False

    fetch.download_all(raw_dir, client)
    data_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".refresh-", dir=data_dir.parent))
    try:
        old_meta = data_dir / "meta.json"
        if old_meta.exists():
            shutil.copyfile(old_meta, staging / "meta.json")
        meta = build.build(raw_dir, staging, today=today)
        changed = content_changed(data_dir, staging)
        _write_github_output(changed, _month(meta, today))
        write_status(staging / "status.json", today)
        _swap_dir(staging, data_dir)
    except BaseException:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise
    return changed


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid date: {value}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m pipeline.refresh",
        description="Check the City's dates and refresh the published data when needed.",
    )
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--today", type=_parse_date)
    args = parser.parse_args(argv)

    today = args.today or datetime.now(TORONTO).date()
    try:
        with httpx.Client() as client:
            changed = refresh(
                args.raw, args.data, force=args.force, today=today, client=client
            )
    except (FetchError, DataCheckError, OSError, ValueError) as exc:
        print(f"Refresh failed: {exc}", file=sys.stderr)
        return 1
    if changed:
        print(f"Data changed; updated {args.data}")
    else:
        print(f"Data unchanged; checked {today.isoformat()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
