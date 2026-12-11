"""Build italy_diesel_supply.html from italy_diesel_supply.csv.

Stacked chart of the gas oil / diesel supplied in Italy, split into refined in
Italy, imported from the EU and imported from the rest of the world. Monthly or
annual, in thousand tonnes or as a share; the switching is done in the browser.
The page layout lives in src/templates/italy_diesel_supply.html.

Usage:
    python src/generate_diesel_supply_chart.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TEMPLATE = HERE / "templates" / "italy_diesel_supply.html"
MONTHS_IT = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
             "settembre", "ottobre", "novembre", "dicembre"]


def render_html(df: pd.DataFrame, product: str) -> str:
    df = df.sort_values("month")
    rows = json.loads(df.to_json(orient="records"))  # NaN -> null

    last_year, last_month = map(int, df["month"].iloc[-1].split("-"))
    partial = ""
    if last_month < 12:
        partial = f"* {last_year}: dati disponibili da gennaio a {MONTHS_IT[last_month - 1]}."

    return (
        TEMPLATE.read_text(encoding="utf-8")
        .replace("__PAYLOAD__", json.dumps({"rows": rows}, ensure_ascii=False))
        .replace("__PRODUCT__", product)
        .replace("__PARTIAL__", partial)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-i", "--input", default=str(ROOT / "data" / "italy_diesel_supply.csv"))
    parser.add_argument("-o", "--output", default=str(ROOT / "plot" / "italy_diesel_supply.html"))
    parser.add_argument("--product", default="gasolio e diesel (O4671)",
                        help="product name shown in the footnote; match the --siec used for the CSV")
    args = parser.parse_args()

    df = pd.read_csv(args.input, dtype={"month": str})
    Path(args.output).write_text(render_html(df, args.product), encoding="utf-8")
    print(f"Wrote {args.output} ({len(df)} months)")


if __name__ == "__main__":
    main()
