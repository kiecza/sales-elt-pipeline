"""Fetch daily BRL/PLN average exchange rates (NBP table A) into raw.nbp_rates."""
import os
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

NBP_URL = "https://api.nbp.pl/api/exchangerates/rates/a/{code}/{start}/{end}/?format=json"
CURRENCY = "brl"
MAX_DAYS = 93  # NBP limit for a single query


def get_engine():
    user = os.environ["WAREHOUSE_USER"]
    password = os.environ["WAREHOUSE_PASSWORD"]
    db = os.environ["WAREHOUSE_DB"]
    host = os.getenv("WAREHOUSE_HOST", "localhost")
    port = os.getenv("WAREHOUSE_PORT", "5433")
    return create_engine(f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}")


def get_date_range(engine):
    """Take the date range from the orders already loaded into raw."""
    query = text(
        "SELECT min(order_purchase_timestamp), max(order_purchase_timestamp) FROM raw.orders"
    )
    with engine.connect() as conn:
        first, last = conn.execute(query).one()
    # timestamps are text like '2016-09-04 21:15:19' -> keep the date part
    return date.fromisoformat(first[:10]), date.fromisoformat(last[:10])


def date_chunks(start, end, max_days=MAX_DAYS):
    """Split [start, end] into periods of at most max_days days."""
    chunk_start = start
    while chunk_start <= end:
        chunk_end = min(chunk_start + timedelta(days=max_days - 1), end)
        yield chunk_start, chunk_end
        chunk_start = chunk_end + timedelta(days=1)


def fetch_rates(start, end):
    url = NBP_URL.format(code=CURRENCY, start=start, end=end)
    response = requests.get(url, timeout=30)
    if response.status_code == 404:  # NBP returns 404 when there are no rates in the period
        return []
    response.raise_for_status()
    return response.json()["rates"]


def main():
    engine = get_engine()
    start, end = get_date_range(engine)
    # a week earlier, so that orders from the first days have a previous rate available
    start -= timedelta(days=7)
    print(f"Fetching {CURRENCY.upper()} rates from {start} to {end}")

    rows = []
    for chunk_start, chunk_end in date_chunks(start, end):
        rates = fetch_rates(chunk_start, chunk_end)
        print(f"  {chunk_start} -> {chunk_end}: {len(rates)} rates")
        rows.extend(rates)

    df = pd.DataFrame(rows).rename(
        columns={"no": "table_no", "effectiveDate": "effective_date", "mid": "mid_rate"}
    )
    df["currency_code"] = CURRENCY.upper()
    df["loaded_at"] = datetime.now(timezone.utc)

    df.to_sql("nbp_rates", engine, schema="raw", if_exists="replace", index=False)
    print(f"raw.nbp_rates: {len(df):,} rows")


if __name__ == "__main__":
    main()