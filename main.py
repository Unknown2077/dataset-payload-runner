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


def _list_payload_files(root: Path) -> list[Path]:
    paths = sorted(root.glob("source/*.json"))
    if not paths:
        raise FileNotFoundError(
            f"No JSON files found under {root / 'source'}. Add at least one *.json payload."
        )
    return paths


def _prompt_choice(paths: list[Path]) -> Path:
    print("Available payload files:")
    for index, path in enumerate(paths, start=1):
        print(f"  {index}) {path}")
    while True:
        raw = input(f"Choose file [1-{len(paths)}]: ").strip()
        if not raw.isdigit():
            print("Enter a positive integer.")
            continue
        choice = int(raw)
        if 1 <= choice <= len(paths):
            return paths[choice - 1]
        print(f"Enter a number between 1 and {len(paths)}.")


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
    base_url, account_uid, token = _load_config()
    paths = _list_payload_files(root)
    chosen = _prompt_choice(paths)
    payload = _read_and_validate_payload(chosen)
    url = _datasets_url(base_url, account_uid)
    _post_dataset(url, token, payload)
    print(f"Success: created dataset from {chosen.name}.")


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
