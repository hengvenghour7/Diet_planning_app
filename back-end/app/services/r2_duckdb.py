import os
from pathlib import Path

import duckdb
import shutil

from dotenv import load_dotenv


# --------------------------------------------------
# ENVIRONMENT CONFIGURATION
# --------------------------------------------------

def find_env_file() -> Path:
    """Find .env by searching this file's parent directories."""
    for directory in Path(__file__).resolve().parents:
        env_file = directory / ".env"
        if env_file.is_file():
            return env_file

    raise FileNotFoundError(
        "Could not find .env in this file's parent directories."
    )


def sql_string(value: str | Path) -> str:
    """Quote a value safely as a DuckDB SQL string literal."""
    escaped = str(value).replace("'", "''")
    return f"'{escaped}'"


ENV_PATH = find_env_file()
load_dotenv(ENV_PATH)

ACCOUNT_ID = os.getenv("ACCOUNT_ID")
ACCESS_KEY_ID = os.getenv("ACCESS_KEY_ID")
SECRET_ACCESS_KEY = os.getenv("SECRET_ACCESS_KEY")

missing_settings = [
    name
    for name, value in {
        "ACCOUNT_ID": ACCOUNT_ID,
        "ACCESS_KEY_ID": ACCESS_KEY_ID,
        "SECRET_ACCESS_KEY": SECRET_ACCESS_KEY,
    }.items()
    if not value
]

if missing_settings:
    raise RuntimeError(
        "Missing R2 environment variables: "
        + ", ".join(missing_settings)
    )


# --------------------------------------------------
# DUCKDB AND R2 CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / "tmp" / "duckdb_spill"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# This is an in-memory connection; it does not create a local .duckdb file.
conn = duckdb.connect(":memory:")

conn.execute("SET threads = 1")
conn.execute("SET preserve_insertion_order = false")
conn.execute(f"SET temp_directory = {sql_string(TEMP_DIR)}")
conn.execute("SET max_temp_directory_size = '2GB'")

conn.execute("INSTALL httpfs")
conn.execute("LOAD httpfs")

ACCOUNT_ID = os.getenv("ACCOUNT_ID_2")
ACCESS_KEY_ID = os.getenv("ACCESS_KEY_ID_2")
SECRET_ACCESS_KEY = os.getenv("SECRET_ACCESS_KEY_2")

# ︾ Creating the database as an index for performence ︾
# if not os.path.exists("nutriment_index.parquet"):
#     print("Generating nutriment_index")
#     conn.execute("""
#         COPY (
#         SELECT
#             code,
#             product_name[1].text AS product,
#             allergens_tags AS allergies,
#             {
#                 'name': item.name,
#                 'value': item.value,
#                 'value_100g': item."100g",
#                 'serving': item.serving,
#                 'unit': item.unit,
#                 'prepared_value': item.prepared_value,
#                 'prepared_100g': item.prepared_100g,
#                 'prepared_serving': item.prepared_serving,
#                 'prepared_unit': item.prepared_unit,
#             } AS item,
#         FROM read_parquet('../back-end/app/data/food.parquet'),
#         UNNEST(nutriments) AS t(item),
#         )
#         TO 'nutriment_index.parquet'
#         (FORMAT PARQUET)
#     """
#     )

# Configure Cloudflare R2
conn.execute("""
    CREATE OR REPLACE SECRET r2_secret (
        TYPE R2,
        KEY_ID $key_id,
        SECRET $secret_key,
        REGION 'auto',
        ENDPOINT $endpoint,
        URL_STYLE 'path'
    )
""", {
    "key_id": ACCESS_KEY_ID,
    "secret_key": SECRET_ACCESS_KEY,
    "endpoint": f"{ACCOUNT_ID}.r2.cloudflarestorage.com"
})

print(
    conn.execute(
        "SELECT current_setting('memory_limit')"
    ).fetchall()
)
def getDataFromFoodFile(limit: int, offset: int):

    BATCH_SIZE:int = 100000
    
    queryOffset: int = offset%BATCH_SIZE
    segmentIndex: int = int((offset)/BATCH_SIZE)

    # COUNT(*) OVER() as dataAmount, for entire file row count
    result = conn.execute("""
                SELECT
                code,
                product_name[1].text AS product,
                list_transform(nutriments, lambda item: {
                'name': item.name,
                'value': item.value,
                'value_100g': item."100g",
                'serving': item.serving,
                'unit': item.unit,
                'prepared_value': item.prepared_value,
                'prepared_100g': item.prepared_100g,
                'prepared_serving': item.prepared_serving,
                'prepared_unit': item.prepared_unit,
                }) AS nutriments,
                FROM read_parquet('r2://dietplan-segments/data_' || ? || '.parquet')
                LIMIT ? OFFSET ?
            """, [str(segmentIndex) , limit, queryOffset]).fetchdf()
    return result
# product_name, code, ingredients_text, nutriments, ingredients


# For filtering. Checkboxes, dropdown filtering functions (all the visual logic is of course in the frontend)
def filterBoxes(trait: str, limit: int, offset: int):
# Filter Logic based on nutriments properties
    result = conn.execute(f"""
        SELECT
            code,
            product,
            allergies,
            list(item) AS nutriments
        FROM read_parquet('nutriment_index.parquet')
        WHERE code IN (
            SELECT code
            FROM read_parquet('nutriment_index.parquet')
            WHERE item.name ILIKE '%{trait}%'
            )
        GROUP BY code, product, allergies
        LIMIT {limit} OFFSET {offset}    
        """).fetchdf()
    return result

def searchField(string: str, limit: int, offset: int):
# Search Logic based on product_name text
    res = conn.execute(f"""
        SELECT 
            code,
            product_name[1].text AS product,
            allergens_tags AS allergies,
            {
                'name': item.name,
                'value': item.value,
                'value_100g': item."100g",
                'serving': item.serving,
                'unit': item.unit,
                'prepared_value': item.prepared_value,
                'prepared_100g': item.prepared_100g,
                'prepared_serving': item.prepared_serving,
                'prepared_unit': item.prepared_unit,
            } AS item,
        FROM read_parquet('nutriment_index.parquet')
        WHERE product ILIKE '%{string}%'
        GROUP BY code, product, allergies
        LIMIT {limit} OFFSET {offset}
    """).fetchdf()
    return res

def testFilterBoxes(limit: int, offset: int):
# Filter Logic based on nutriments properties
    result = conn.execute(f"""
        SELECT *
        FROM read_parquet('nutriment_index.parquet')
        WHERE code IN (
            SELECT code
            FROM read_parquet('nutriment_index.parquet')
            WHERE nutriments_name ILIKE '%sugars%'
            )
        LIMIT {limit} OFFSET {offset}    
    """).fetchdf()

    return result
