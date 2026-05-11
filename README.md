# Dataset payload runner

Small Python CLI that reads API secrets from `.env`, lets you choose a scope folder (`source/` root or a specific subfolder), select one or many JSON files, validates `name` and `table_name`, and POSTs each payload to `POST /api/v1/accounts/{ACCOUNT_UID}/datasets`.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your `BASE_URL` (no trailing slash required), `ACCOUNT_UID`, and `TOKEN` (sent as `Authorization: Bearer …`).

## Run

```bash
python main.py
```

Flow:
- Choose scope:
  - `source/` root only, or
  - one specific subfolder (`source/folder/...`), or
  - `source/**` to include all available folders.
- Choose file(s): `all`, `1,3,5`, or ranges like `2-4`.
- Review preview list, then confirm run with `y`.

After confirmation, the runner POSTs each selected payload with **exactly 1 second** between consecutive POSTs (no pause after the final file). On success it prints a summary with counts and the list of files (paths relative to the project root). On the first validation or API error it stops immediately (fail-fast), prints a summary of successes so far plus the failed file and error message, and exits with code 1.

## Payload JSON

Each file must be a JSON object including non-empty string fields `name` and `table_name`. Other fields are forwarded as-is in the POST body.
