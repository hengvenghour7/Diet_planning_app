import os
from pathlib import Path

import duckdb
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

SOURCE_DIR = BASE_DIR / "data" / "food_segments"
R2_PREFIX = "r2://dietplan-segments"

account_id = os.getenv("ACCOUNT_ID_2")
access_key = os.getenv("ACCESS_KEY_ID_2")
secret_key = os.getenv("SECRET_ACCESS_KEY_2")

if not all([account_id, access_key, secret_key]):
    raise ValueError("Missing Cloudflare R2 credentials")

conn = duckdb.connect()

try:
    conn.execute("INSTALL httpfs")
    conn.execute("LOAD httpfs")

    conn.execute("""
        CREATE OR REPLACE SECRET r2_secret (
            TYPE R2,
            KEY_ID $key_id,
            SECRET $secret_key,
            ACCOUNT_ID $account_id
        )
    """, {
        "key_id": access_key,
        "secret_key": secret_key,
        "account_id": account_id
    })

    files = sorted(SOURCE_DIR.glob("*.parquet"))

    print(f"Found {len(files)} files", flush=True)

    for index, file in enumerate(files, start=1):
        destination = f"{R2_PREFIX}/{file.name}"

        conn.execute(f"""
            COPY (
                SELECT * FROM read_parquet(?)
            )
            TO '{destination}'
            (FORMAT PARQUET)
        """, [str(file)])

        print(
            f"[{index}/{len(files)}] Uploaded {file.name}",
            flush=True
        )

    print("Upload complete.")

finally:
    conn.close()