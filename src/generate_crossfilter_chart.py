"""Build timeseries_scatter_crossfilter.html from benzina_diesel_brent_IT.csv.

Left: weekly time series of Italian petrol and diesel without taxes and Brent
(all EUR/L). Right: Brent vs diesel scatter, coloured by period. Brushing a time
range highlights its points and fits an OLS line to them; that is done in the
browser. The page layout lives in src/templates/timeseries_scatter_crossfilter.html;
this script only fills in the data.

Usage:
    python src/generate_crossfilter_chart.py
    python src/generate_crossfilter_chart.py -i other.csv -o other.html
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # repo root: CSVs in data/, charts in plot/
TEMPLATE = HERE / "templates" / "timeseries_scatter_crossfilter.html"
# Colours used in the original chart; later periods cycle through the list.
COLORS = ["#9aa0a6", "#2a78d6", "#e34948", "#eda100", "#1baf7a", "#4a3aa7", "#eb6834", "#c2399b", "#0f8f9e", "#7a5c3e"]


def build_payload(df: pd.DataFrame) -> dict:
    """The PAYLOAD object the page's script reads."""
    df = df.dropna(subset=["benzina_IT_no_tax_eur_l", "diesel_IT_no_tax_eur_l", "brent_eur_l"])
    df = df.sort_values("date")
    rows = [
        {"d": r.date, "benzina": r.benzina_IT_no_tax_eur_l, "diesel": r.diesel_IT_no_tax_eur_l,
         "brent": r.brent_eur_l, "period": r.period}
        for r in df.itertuples(index=False)
    ]
    periods = sorted(df["period"].unique())
    colors = {p: COLORS[i % len(COLORS)] for i, p in enumerate(periods)}
    return {"rows": rows, "colors": colors}


def render_html(df: pd.DataFrame) -> str:
    payload = build_payload(df)
    return (
        TEMPLATE.read_text(encoding="utf-8")
        .replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False))
        .replace("__N__", str(len(payload["rows"])))
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-i", "--input", default=str(ROOT / "data" / "benzina_diesel_brent_IT.csv"))
    parser.add_argument("-o", "--output", default=str(ROOT / "plot" / "timeseries_scatter_crossfilter.html"))
    args = parser.parse_args()

    df = pd.read_csv(args.input, dtype={"date": str, "period": str})
    Path(args.output).write_text(render_html(df), encoding="utf-8")
    print(f"Wrote {args.output} ({len(df)} weeks)")


if __name__ == "__main__":
    main()
