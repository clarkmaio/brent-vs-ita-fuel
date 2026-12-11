"""Rebuild benzina_diesel_brent_IT.csv from its public sources.

Sources
-------
- EU Weekly Oil Bulletin, price history (European Commission, DG ENER),
  sheet "Prices wo taxes", Italy columns, EUR per 1000 L.
- FRED DCOILBRENTEU: Brent spot price, USD per barrel (daily).
- FRED DEXUSEU: USD per EUR exchange rate (daily).

Each bulletin date is joined to the FRED values for that same day. Weeks where
either FRED series has no value that day (holidays) are dropped, as in the
original file.

Usage:
    python src/generate_csv.py                    # full history to today
    python src/generate_csv.py --end 2026-06-22  # stop at a date
"""

from __future__ import annotations

import argparse
import io
import urllib.request
from pathlib import Path

import pandas as pd

OIL_BULLETIN_URL = (
    "https://energy.ec.europa.eu/document/download/"
    "906e60ca-8b6a-44e7-8589-652854d2fd3f_en"
    "?filename=Weekly_Oil_Bulletin_Prices_History_maticni_4web.xlsx"
)
ROOT = Path(__file__).resolve().parent.parent  # repo root; CSVs go to data/
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
LITRES_PER_BARREL = 158.987
COLUMNS = [
    "date",
    "benzina_IT_no_tax_eur_l",
    "diesel_IT_no_tax_eur_l",
    "brent_usd_barrel",
    "eurusd_rate",
    "brent_eur_l",
    "year",
    "period",
]


def _download(url: str) -> bytes:
    # Python's default User-Agent on purpose: FRED rejects unrecognised ones.
    with urllib.request.urlopen(url, timeout=120) as resp:
        return resp.read()


def fetch_oil_bulletin_it() -> pd.DataFrame:
    """Italian petrol (Euro-super 95) and diesel prices without taxes, EUR/L."""
    raw = pd.read_excel(io.BytesIO(_download(OIL_BULLETIN_URL)), sheet_name="Prices wo taxes")
    df = raw[[raw.columns[0], "IT_price_wo_tax_euro95", "IT_price_wo_tax_diesel"]].copy()
    df.columns = ["date", "benzina", "diesel"]
    # The first rows hold labels/units and the bottom holds notes: keep real dates only.
    df["date"] = pd.to_datetime(df["date"], errors="coerce", format="mixed")
    df = df.dropna(subset=["date"])
    df[["benzina", "diesel"]] = df[["benzina", "diesel"]].apply(pd.to_numeric, errors="coerce")
    df["benzina_IT_no_tax_eur_l"] = df["benzina"] / 1000
    df["diesel_IT_no_tax_eur_l"] = df["diesel"] / 1000
    return df[["date", "benzina_IT_no_tax_eur_l", "diesel_IT_no_tax_eur_l"]]


def fetch_fred(series: str, name: str) -> pd.DataFrame:
    """A daily FRED series as columns date, <name>; missing days ('.') dropped."""
    df = pd.read_csv(io.BytesIO(_download(FRED_URL.format(series=series))), na_values=".")
    df.columns = ["date", name]
    df["date"] = pd.to_datetime(df["date"])
    return df.dropna()


def build_dataset(start: str = "2005-01-01", end: str | None = None) -> pd.DataFrame:
    """Download all sources and return the dataset in the CSV's layout."""
    fuel = fetch_oil_bulletin_it()
    brent = fetch_fred("DCOILBRENTEU", "brent_usd_barrel")
    fx = fetch_fred("DEXUSEU", "eurusd_rate")

    df = fuel.merge(brent, on="date").merge(fx, on="date").dropna()
    df = df[df["date"] >= pd.Timestamp(start)]
    if end:
        df = df[df["date"] <= pd.Timestamp(end)]
    df = df.sort_values("date").reset_index(drop=True)

    df["brent_eur_l"] = df["brent_usd_barrel"] / df["eurusd_rate"] / LITRES_PER_BARREL
    df["year"] = df["date"].dt.year
    df["period"] = df["year"].map(lambda y: "2005-2020" if y <= 2020 else str(y))

    df = df.round(
        {
            "benzina_IT_no_tax_eur_l": 4,
            "diesel_IT_no_tax_eur_l": 4,
            "brent_usd_barrel": 2,
            "eurusd_rate": 4,
            "brent_eur_l": 4,
        }
    )
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return df[COLUMNS]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default="2005-01-01", help="first date to keep (YYYY-MM-DD)")
    parser.add_argument("--end", default=None, help="last date to keep (YYYY-MM-DD); default: latest")
    parser.add_argument("-o", "--output", default=str(ROOT / "data" / "benzina_diesel_brent_IT.csv"))
    args = parser.parse_args()

    df = build_dataset(args.start, args.end)
    df.to_csv(args.output, index=False)
    print(f"Wrote {len(df)} rows ({df['date'].iloc[0]} to {df['date'].iloc[-1]}) to {args.output}")


if __name__ == "__main__":
    main()
