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

FOOD_PARQUET = "r2://dietplan/food_sample.parquet"


# --------------------------------------------------
# COMMON FOOD QUERY
# --------------------------------------------------

def _fetch_foods(
    where_clause: str,
    parameters: list,
    limit: int,
    offset: int,
):
    """Fetch a page of foods from the Parquet file in R2."""

    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit must be a positive integer")

    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValueError("offset must be a non-negative integer")

    query = f"""
        SELECT
            code,
            product,
            CAST(NULL AS VARCHAR[]) AS allergies,
            nutriments
        FROM read_parquet({sql_string(FOOD_PARQUET)}) AS food
        WHERE {where_clause}
        LIMIT ? OFFSET ?
    """

    return conn.execute(
        query,
        [*parameters, limit, offset],
    ).fetchdf()


# --------------------------------------------------
# GET FOODS
# --------------------------------------------------

def getDataFromFoodFile(limit: int = 20, offset: int = 0):
    """Return a page of foods."""
    return _fetch_foods(
        where_clause="TRUE",
        parameters=[],
        limit=limit,
        offset=offset,
    )


# --------------------------------------------------
# FILTER BY NUTRIENT
# --------------------------------------------------

def filterBoxes(
    trait: str,
    limit: int = 20,
    offset: int = 0,
):
    """Return foods whose nutriments include the requested trait."""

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
        offset=offset,
    )


# --------------------------------------------------
# SEARCH BY PRODUCT NAME
# --------------------------------------------------

def searchField(
    string: str,
    limit: int = 20,
    offset: int = 0,
):
    """Search products by name."""
    if not string or not string.strip():
        raise ValueError("Search string cannot be empty")

    return _fetch_foods(
        where_clause="product ILIKE '%' || ? || '%'",
        parameters=[string.strip()],
        limit=limit,
        offset=offset,
    )


# --------------------------------------------------
# TEST HELPERS
# --------------------------------------------------

def testFilterBoxes(limit: int = 20, offset: int = 0):
    return filterBoxes(
        trait="sugars",
        limit=limit,
        offset=offset,
    )


def testR2Connection():
    """Return the number of rows in the R2 Parquet file."""
    result = conn.execute(
        f"""
        SELECT COUNT(*)
        FROM read_parquet({sql_string(FOOD_PARQUET)})
        """
    ).fetchone()

    return result[0]


def close_connection():
    """Close the DuckDB connection when the app shuts down."""
    conn.close()