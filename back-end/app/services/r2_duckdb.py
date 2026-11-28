
import os
from pathlib import Path

import duckdb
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
# DUCKDB CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

def sql_string(value: str) -> str:
    """Escape a value for use as a SQL string literal."""
    return "'" + value.replace("'", "''") + "'"

TEMP_DIR = BASE_DIR / "tmp" / "duckdb_spill"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

conn = duckdb.connect()

# DuckDB configuration
conn = duckdb.connect()

conn.execute("SET threads = 1")
conn.execute("SET preserve_insertion_order = false")

# Increase DuckDB's managed memory limit
conn.execute("SET memory_limit = '256MB'")

# Allow DuckDB to spill intermediate data to disk
conn.execute(f"SET temp_directory = {sql_string(str(TEMP_DIR))}")
conn.execute("SET max_temp_directory_size = '2GB'")

# Load HTTPFS extension
conn.execute("INSTALL httpfs")
conn.execute("LOAD httpfs")


# --------------------------------------------------
# CLOUDFLARE R2 CONNECTION
# --------------------------------------------------

def sql_string(value: str) -> str:
    """Safely escape SQL string values."""
    return "'" + value.replace("'", "''") + "'"


conn.execute(
    f"""
    CREATE OR REPLACE SECRET r2_secret (
        TYPE R2,
        KEY_ID {sql_string(ACCESS_KEY_ID)},
        SECRET {sql_string(SECRET_ACCESS_KEY)},
        ACCOUNT_ID {sql_string(ACCOUNT_ID)}
    )
    """
)

FOOD_PARQUET = "r2://dietplan/food.parquet"


# --------------------------------------------------
# COMMON FOOD QUERY
# --------------------------------------------------

def _fetch_foods(
    where_clause: str,
    parameters: list,
    limit: int,
    offset: int
):
    """
    Fetch food records from Cloudflare R2.

    Results are paginated to avoid loading the entire
    Parquet dataset into application memory.
    """

    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit must be a positive integer")

    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValueError("offset must be a non-negative integer")

    query = f"""
        SELECT
            code,

            product_name[1].text AS product,

            allergens_tags AS allergies,

            list_transform(
                nutriments,
                item -> struct_pack(
                    name := item.name,
                    value := item.value,
                    value_100g := item."100g",
                    serving := item.serving,
                    unit := item.unit,
                    prepared_value := item.prepared_value,
                    prepared_100g := item.prepared_100g,
                    prepared_serving := item.prepared_serving,
                    prepared_unit := item.prepared_unit
                )
            ) AS nutriments

        FROM read_parquet('{FOOD_PARQUET}') AS food

        WHERE {where_clause}

        LIMIT ? OFFSET ?
    """

    return conn.execute(
        query,
        [*parameters, limit, offset]
    ).fetchdf()


# --------------------------------------------------
# GET ALL FOODS (PAGINATED)
# --------------------------------------------------

def getDataFromFoodFile(limit: int = 20, offset: int = 0):
    return _fetch_foods(
        where_clause="TRUE",
        parameters=[],
        limit=limit,
        offset=offset
    )


# --------------------------------------------------
# FILTER BY NUTRIENT
# --------------------------------------------------

def filterBoxes(
    trait: str,
    limit: int = 20,
    offset: int = 0
):
    if not trait or not trait.strip():
        raise ValueError("Nutrient trait cannot be empty")

    return _fetch_foods(
        where_clause="""
            len(
                list_filter(
                    nutriments,
                    item -> item.name ILIKE '%' || ? || '%'
                )
            ) > 0
        """,
        parameters=[trait.strip()],
        limit=limit,
        offset=offset
    )


# --------------------------------------------------
# SEARCH FOOD BY PRODUCT NAME
# --------------------------------------------------

def searchField(
    string: str,
    limit: int = 20,
    offset: int = 0
):
    if not string or not string.strip():
        raise ValueError("Search string cannot be empty")

    return _fetch_foods(
        where_clause="""
            product_name[1].text ILIKE '%' || ? || '%'
        """,
        parameters=[string.strip()],
        limit=limit,
        offset=offset
    )


# --------------------------------------------------
# TEST FUNCTIONS
# --------------------------------------------------

def testFilterBoxes(limit: int = 20, offset: int = 0):
    return filterBoxes(
        trait="sugars",
        limit=limit,
        offset=offset
    )


def testR2Connection():
    """Test whether DuckDB can read the R2 Parquet file."""

    result = conn.execute(
        f"""
        SELECT COUNT(*)
        FROM read_parquet('{FOOD_PARQUET}')
        """
    ).fetchone()

    return result[0]
