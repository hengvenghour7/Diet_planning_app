import os

import duckdb
from dotenv import load_dotenv

load_dotenv()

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
        "Missing required R2 environment variables: " + ", ".join(missing_settings)
    )


def sql_string(value: str) -> str:
    """Escape a value for use as a SQL string literal."""
    return "'" + value.replace("'", "''") + "'"


# Keep DuckDB's memory use within a small hosted instance's limits.
os.makedirs("./tmp", exist_ok=True)
conn = duckdb.connect()
# conn.execute("SET memory_limit='400MB'")
conn.execute("SET memory_limit = '200MB'")
# conn.execute("SET temp_directory='./tmp'")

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

FOOD_PARQUET = "r2://dietplan/food.parquet"


def _fetch_foods(where_clause: str, parameters: list, limit: int, offset: int):
    """Fetch food rows directly from R2 without a local generated index."""
    return conn.execute(
        f"""
        SELECT
            code,
            product_name[1].text AS product,
            allergens_tags AS allergies,
            list_transform(
                nutriments,
                lambda item : struct_pack(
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
        ORDER BY code
        LIMIT ? OFFSET ?
        """,
        [*parameters, limit, offset],
    ).fetchdf()


def getDataFromFoodFile(limit: int, offset: int):

    result = conn.execute("""
        SELECT
            code,
            product_name[1].text AS product,
            allergens_tags AS allergies,

            list_transform(
                nutriments,
                lambda item : struct_pack(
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

        FROM read_parquet('r2://dietplan/food.parquet')

        LIMIT ? OFFSET ?

    """, [limit, offset]).fetchdf()

    return result


def filterBoxes(trait: str, limit: int, offset: int):
    return _fetch_foods(
        "len(list_filter(nutriments, item -> item.name ILIKE '%' || ? || '%')) > 0",
        [trait],
        limit,
        offset,
    )


def searchField(string: str, limit: int, offset: int):
    return _fetch_foods(
        "product_name[1].text ILIKE '%' || ? || '%'",
        [string],
        limit,
        offset,
    )


def testFilterBoxes(limit: int, offset: int):
    return filterBoxes("sugars", limit, offset)