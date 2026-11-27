import os
import duckdb
import shutil
from dotenv import load_dotenv

load_dotenv()

ACCOUNT_ID = os.getenv("ACCOUNT_ID")
ACCESS_KEY_ID = os.getenv("ACCESS_KEY_ID")
SECRET_ACCESS_KEY = os.getenv("SECRET_ACCESS_KEY")

# Raw DuckDB connection (not SQLAlchemy)
conn = duckdb.connect()
conn.execute("SET memory_limit='12GB'")
conn.execute("SET temp_directory='./tmp'")
# Enable HTTPFS for S3/R2
conn.execute("INSTALL httpfs")
conn.execute("LOAD httpfs")

# Configure Cloudflare R2 authentication
conn.execute(f"""
    CREATE OR REPLACE SECRET r2_secret (
        TYPE R2,
        KEY_ID '{ACCESS_KEY_ID}',
        SECRET '{SECRET_ACCESS_KEY}',
        ACCOUNT_ID '{ACCOUNT_ID}'
    )
""")

print("Cloudflare R2 connected!")


# ︾ Creating the database as an index for performence ︾
if not os.path.exists("nutriment_index.parquet"):
    print("Generating nutriment_index")
    conn.execute("""
        COPY (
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
        FROM read_parquet('../back-end/app/data/food.parquet'),
        UNNEST(nutriments) AS t(item),
        )
        TO 'nutriment_index.parquet'
        (FORMAT PARQUET)
    """
    )

print(
    conn.execute(
        "SELECT current_setting('memory_limit')"
    ).fetchall()
)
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
            product,
            allergies,
            list(item) AS nutriments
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