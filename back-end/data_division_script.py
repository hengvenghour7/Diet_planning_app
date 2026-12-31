import os
from pathlib import Path

import duckdb
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

SOURCE_FILE = "r2://dietplan/food.parquet"
OUTPUT_DIR = BASE_DIR / "data" / "food_segments"
BATCH_SIZE = 100000

ACCOUNT_ID = os.getenv("ACCOUNT_ID")
ACCESS_KEY_ID = os.getenv("ACCESS_KEY_ID")
SECRET_ACCESS_KEY = os.getenv("SECRET_ACCESS_KEY")

if not all([ACCOUNT_ID, ACCESS_KEY_ID, SECRET_ACCESS_KEY]):
    raise ValueError("Missing Cloudflare R2 credentials in .env")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

if any(OUTPUT_DIR.iterdir()):
    raise RuntimeError("Output folder must be empty.")

conn = duckdb.connect()

try:
    conn.execute("SET memory_limit='12GB'")
    conn.execute("SET threads=1")
    conn.execute("SET preserve_insertion_order=true")

    conn.execute("INSTALL httpfs")
    conn.execute("LOAD httpfs")

    conn.execute("""
        CREATE OR REPLACE SECRET r2_secret (
            TYPE R2,
            KEY_ID $key_id,
            SECRET $secret_key,
            ACCOUNT_ID $account_id,
            REGION 'auto'
        )
    """, {
        "key_id": ACCESS_KEY_ID,
        "secret_key": SECRET_ACCESS_KEY,
        "account_id": ACCOUNT_ID
    })

    start = 0
    batch_number = 0

    print(f"Source: {SOURCE_FILE}", flush=True)
    print(f"Output: {OUTPUT_DIR}", flush=True)
    print("Starting segmentation...", flush=True)

    while True:
        target = OUTPUT_DIR / f"data_{batch_number}.parquet"
        temporary = OUTPUT_DIR / f"data_{batch_number}.partial"

        print(
            f"Processing batch {batch_number}, "
            f"offset {start:,}...",
            flush=True
        )

        path = str(temporary).replace("'", "''")

        row_count = conn.execute(f"""
            COPY (
                SELECT *
                FROM read_parquet(?)
                LIMIT ? OFFSET ?
            )
            TO '{path}'
            (FORMAT PARQUET, COMPRESSION ZSTD)
        """, [SOURCE_FILE, BATCH_SIZE, start]).fetchone()[0]

        if row_count == 0:
            temporary.unlink(missing_ok=True)
            break

        temporary.rename(target)

        print(
            f"Created {target.name} — {row_count:,} rows",
            flush=True
        )

        if row_count < BATCH_SIZE:
            break

        start += row_count
        batch_number += 1

    print(f"Finished! Files saved to {OUTPUT_DIR}", flush=True)

finally:
    conn.close()