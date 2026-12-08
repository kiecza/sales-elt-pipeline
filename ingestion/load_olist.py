"""Load raw Olist CSV files into the `raw` schema of the warehouse."""
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "olist"

# plik CSV -> nazwa tabeli w schemacie raw
TABLES = {
    "olist_customers_dataset.csv": "customers",
    "olist_geolocation_dataset.csv": "geolocation",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_order_reviews_dataset.csv": "order_reviews",
    "olist_orders_dataset.csv": "orders",
    "olist_products_dataset.csv": "products",
    "olist_sellers_dataset.csv": "sellers",
    "product_category_name_translation.csv": "category_translation",
}


def get_engine():
    user = os.environ["WAREHOUSE_USER"]
    password = os.environ["WAREHOUSE_PASSWORD"]
    db = os.environ["WAREHOUSE_DB"]
    host = os.getenv("WAREHOUSE_HOST", "localhost")
    port = os.getenv("WAREHOUSE_PORT", "5433")
    return create_engine(f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}")


def main():
    engine = get_engine()
    for file_name, table_name in TABLES.items():
        df = pd.read_csv(DATA_DIR / file_name, dtype=str)
        df.to_sql(
            table_name,
            engine,
            schema="raw",
            if_exists="replace",
            index=False,
            chunksize=10_000,
            method="multi",
        )
        print(f"raw.{table_name}: {len(df):,} rows")


if __name__ == "__main__":
    main()