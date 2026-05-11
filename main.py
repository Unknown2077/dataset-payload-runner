from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Final, cast

import requests
from dotenv import dotenv_values

_ENV_NAMES: Final[tuple[str, ...]] = ("BASE_URL", "ACCOUNT_UID", "TOKEN")


def _load_config() -> tuple[str, str, str]:
    env_path = Path(".env")
    if not env_path.is_file():
        raise FileNotFoundError(
            "Missing .env in the project root. Copy .env.example to .env and set "
            f"{', '.join(_ENV_NAMES)}."
        )
    values = dotenv_values(env_path)
    missing: list[str] = []
    for name in _ENV_NAMES:
        raw = values.get(name)
        if raw is None or not str(raw).strip():
            missing.append(name)
    if missing:
        raise RuntimeError(
            "Set these keys in .env (values must be non-empty): " + ", ".join(missing)
        )
    base_url = str(values["BASE_URL"]).strip().rstrip("/")
    account_uid = str(values["ACCOUNT_UID"]).strip()
    token = str(values["TOKEN"]).strip()
    return base_url, account_uid, token


def _list_subdirectories(source_dir: Path) -> list[Path]:
    subdirs = [path for path in source_dir.rglob("*") if path.is_dir()]
    return sorted(subdirs, key=lambda item: str(item.relative_to(source_dir)))


def _prompt_scope(source_dir: Path) -> Path:
    subdirs = _list_subdirectories(source_dir)
    print("Scope options:")
    print("  0) source/ (root only)")
    for index, directory in enumerate(subdirs, start=1):
        relative = directory.relative_to(source_dir)
        print(f"  {index}) source/{relative}")
    while True:
        upper = len(subdirs)
        raw = input(f"Choose scope [0-{upper}]: ").strip()
        if not raw.isdigit():
            print("Enter a non-negative integer.")
            continue
        choice = int(raw)
        if choice == 0:
            return source_dir
        if 1 <= choice <= upper:
            return subdirs[choice - 1]
        print(f"Enter a number between 0 and {upper}.")


def _list_payload_files(scope_dir: Path) -> list[Path]:
    paths = sorted(scope_dir.glob("*.json"))
    if not paths:
        raise FileNotFoundError(
            f"No JSON files found under {scope_dir}. Add at least one *.json payload."
        )
    return paths


def _parse_batch_indexes(raw: str, upper: int) -> list[int]:
    cleaned = raw.strip().lower()
    if cleaned == "all":
        return list(range(1, upper + 1))
    tokens = [token.strip() for token in cleaned.split(",") if token.strip()]
    if not tokens:
        raise ValueError("Input cannot be empty.")

    indexes: set[int] = set()
    for token in tokens:
        if "-" in token:
            bounds = token.split("-", maxsplit=1)
            if len(bounds) != 2 or not bounds[0].isdigit() or not bounds[1].isdigit():
                raise ValueError(f"Invalid range: {token}")
            start = int(bounds[0])
            end = int(bounds[1])
            if start > end:
                raise ValueError(f"Range start must be <= end: {token}")
            if start < 1 or end > upper:
                raise ValueError(f"Range out of bounds: {token}")
            for value in range(start, end + 1):
                indexes.add(value)
            continue

        if not token.isdigit():
            raise ValueError(f"Invalid index: {token}")
        value = int(token)
        if value < 1 or value > upper:
            raise ValueError(f"Index out of bounds: {token}")
        indexes.add(value)

    return sorted(indexes)


def _prompt_batch_choices(paths: list[Path], root_dir: Path) -> list[Path]:
    print("Available payload files:")
    for index, path in enumerate(paths, start=1):
        relative = path.relative_to(root_dir)
        print(f"  {index}) {relative}")
    print("Batch selection examples: all | 1,3,5 | 2-4 | 1,3-6")

    while True:
        raw = input(f"Choose files [1-{len(paths)} or all]: ").strip()
        try:
            indexes = _parse_batch_indexes(raw, len(paths))
        except ValueError as exc:
            print(f"Invalid input: {exc}")
            continue
        return [paths[index - 1] for index in indexes]


def _read_and_validate_payload(path: Path) -> dict[str, object]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"Cannot read payload file {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Payload in {path} must be a JSON object.")
    payload = cast(dict[str, object], data)
    for field in ("name", "table_name"):
        if field not in payload:
            raise ValueError(f"Missing required field {field!r} in {path}.")
        value = payload[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Field {field!r} in {path} must be a non-empty string."
            )
    return payload


def _datasets_url(base_url: str, account_uid: str) -> str:
    return f"{base_url}/api/v1/accounts/{account_uid}/datasets"


def _post_dataset(url: str, token: str, body: dict[str, object]) -> None:
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        response = requests.post(url, headers=headers, json=body, timeout=60)
    except requests.RequestException as exc:
        raise RuntimeError(f"Request failed: {exc}") from exc
    if response.ok:
        return
    detail = response.text.strip() or response.reason
    raise RuntimeError(
        f"API returned {response.status_code} {response.reason} for {response.url}. "
        f"Body: {detail}"
    )


def main() -> None:
    root = Path(__file__).resolve().parent
    source_dir = root / "source"
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Missing source directory: {source_dir}")

    base_url, account_uid, token = _load_config()
    url = _datasets_url(base_url, account_uid)
    scope_dir = _prompt_scope(source_dir)
    paths = _list_payload_files(scope_dir)
    chosen_paths = _prompt_batch_choices(paths, root)

    for path in chosen_paths:
        payload = _read_and_validate_payload(path)
        _post_dataset(url, token, payload)
        print(f"Success: created dataset from {path.name}.")
    print(f"Done: {len(chosen_paths)} file(s) processed from {scope_dir}.")


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
