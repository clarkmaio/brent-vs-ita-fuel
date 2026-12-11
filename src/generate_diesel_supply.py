"""Build italy_diesel_supply.csv: where the gas oil / diesel used in Italy comes from.

Monthly, in thousand tonnes, from Eurostat (free API, no key):
- nrg_cb_oilm (oil supply balance): Italian refinery output, exports and
  gross inland deliveries (= consumption).
- nrg_ti_oilm (oil imports by partner country): imports split by origin.

Columns
-------
refined_it        refinery output minus exports: Italian-refined product kept in Italy
import_eu         imports from the 27 current EU member states
import_rest       all other imports (total minus EU-27)
consumption       gross inland deliveries, observed (for reference)
refinery_output, exports, imports_total, top_rest_partner (largest non-EU origin)

The three supply columns add up to Italian supply; it differs from consumption
by stock changes, bunkers and statistical differences. The EU is the fixed
EU-27 (2020) membership for every year, so the UK counts as "rest" throughout.

Usage:
    python src/generate_diesel_supply.py                 # gas oil + diesel (default)
    python src/generate_diesel_supply.py --siec O46711   # road diesel only
"""

from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{dataset}?{query}"
EU27 = ["AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "EL", "HU", "IE", "IT",
        "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE"]
# Partner codes that are regions or totals rather than single countries.
PARTNER_AGGREGATES = {"TOTAL", "EU27_2020", "EU28", "EX_YU_OTH", "EX_SU_OTH", "EUR_OTH", "AFR_OTH",
                      "AME_LAT", "AME_OTH", "ASI_NME", "ASI_NME_OTH", "ASI_OTH", "NSP"}


def fetch_eurostat(dataset: str, **filters: str | list[str]) -> pd.DataFrame:
    """A Eurostat dataset as a long DataFrame: one column per dimension plus 'value'."""
    parts = []
    for key, val in filters.items():
        for v in [val] if isinstance(val, str) else val:
            parts.append(f"{key}={v}")
    with urllib.request.urlopen(API.format(dataset=dataset, query="&".join(parts)), timeout=180) as resp:
        js = json.load(resp)

    dims, sizes = js["id"], js["size"]
    codes = [sorted(js["dimension"][d]["category"]["index"], key=js["dimension"][d]["category"]["index"].get)
             for d in dims]
    rows = []
    for flat, value in js["value"].items():  # JSON-stat: values keyed by flat index
        flat, pos = int(flat), []
        for size in reversed(sizes):
            pos.append(flat % size)
            flat //= size
        pos.reverse()
        rows.append({d: codes[i][pos[i]] for i, d in enumerate(dims)} | {"value": value})
    return pd.DataFrame(rows)


def build_dataset(siec: str = "O4671", geo: str = "IT") -> pd.DataFrame:
    bal = fetch_eurostat("nrg_cb_oilm", geo=geo, siec=siec, unit="THS_T",
                         nrg_bal=["TO_RPI_RO", "EXP", "IMP", "GID_OBS"])
    bal = bal.pivot(index="time", columns="nrg_bal", values="value")

    imp = fetch_eurostat("nrg_ti_oilm", geo=geo, siec=siec, unit="THS_T")
    imp = imp.pivot(index="time", columns="partner", values="value").fillna(0.0)
    eu = imp[[c for c in EU27 if c in imp.columns]].sum(axis=1)
    rest_countries = [c for c in imp.columns if c not in PARTNER_AGGREGATES and c not in EU27]

    df = pd.DataFrame({
        "refinery_output": bal["TO_RPI_RO"],
        "exports": bal["EXP"],
        "imports_total": imp["TOTAL"],
        "consumption": bal["GID_OBS"],
    })
    df["refined_it"] = (df["refinery_output"] - df["exports"]).clip(lower=0)
    df["import_eu"] = eu
    df["import_rest"] = (imp["TOTAL"] - eu).clip(lower=0)
    df["top_rest_partner"] = imp[rest_countries].idxmax(axis=1).where(imp[rest_countries].max(axis=1) > 0)

    # Keep months where both the balance and the import breakdown are published.
    df = df.dropna(subset=["refinery_output", "exports", "imports_total"]).sort_index()
    df.index.name = "month"
    cols = ["refined_it", "import_eu", "import_rest", "consumption",
            "refinery_output", "exports", "imports_total", "top_rest_partner"]
    out = df[cols].reset_index()
    num = out.select_dtypes("number").columns
    out[num] = out[num].round(1)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--siec", default="O4671",
                        help="Eurostat product code: O4671 gas oil and diesel (default), O46711 road diesel")
    parser.add_argument("-o", "--output", default=str(ROOT / "data" / "italy_diesel_supply.csv"))
    args = parser.parse_args()

    df = build_dataset(args.siec)
    df.to_csv(args.output, index=False)
    print(f"Wrote {len(df)} months ({df['month'].iloc[0]} to {df['month'].iloc[-1]}) to {args.output}")


if __name__ == "__main__":
    main()
