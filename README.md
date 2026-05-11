# Dataset payload runner

Small Python CLI that reads API secrets from `.env`, lets you pick a JSON file under `source/`, validates `name` and `table_name`, and POSTs the object to `POST /api/v1/accounts/{ACCOUNT_UID}/datasets`.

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

Choose a numbered file when prompted. On any HTTP error (including 409 conflicts / duplicates), the program exits with code 1 and prints status, URL, and response body.

## Payload JSON

Each file must be a JSON object including non-empty string fields `name` and `table_name`. Other fields are forwarded as-is in the POST body.
