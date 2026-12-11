"""Can the change in the Brent ~ Italian diesel relation be explained by lower diesel imports?

Joins the weekly prices (data/benzina_diesel_brent_IT.csv, averaged by month)
with the Eurostat supply data (data/italy_diesel_supply.csv) and tests whether
the diesel margin over Brent moves with the share of Italian supply that is
imported.

Margin = Italian diesel price without taxes − Brent, both in EUR/L. It includes
refining, logistics and retail margin, so it is a stand-in for the diesel crack.

Outputs
-------
data/monthly_margin_supply.csv   the joined monthly dataset
analysis/imports_vs_margin.md    tables and regression results
plot/imports_vs_margin.html      margin vs import share over time

Usage:
    python src/analysis_imports_vs_margin.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PRICES = ROOT / "data" / "benzina_diesel_brent_IT.csv"
SUPPLY = ROOT / "data" / "italy_diesel_supply.csv"
OUT_CSV = ROOT / "data" / "monthly_margin_supply.csv"
OUT_MD = ROOT / "analysis" / "imports_vs_margin.md"
OUT_HTML = ROOT / "plot" / "imports_vs_margin.html"
TEMPLATE = HERE / "templates" / "imports_vs_margin.html"
BREAK = "2022-03"  # Russia's invasion of Ukraine: start of the high-margin regime
HAC = {"cov_type": "HAC", "cov_kwds": {"maxlags": 6}}  # standard errors robust to autocorrelation


def build_monthly() -> pd.DataFrame:
    p = pd.read_csv(PRICES, parse_dates=["date"])
    p["month"] = p["date"].dt.strftime("%Y-%m")
    prices = p.groupby("month")[["diesel_IT_no_tax_eur_l", "benzina_IT_no_tax_eur_l", "brent_eur_l"]].mean()
    supply = pd.read_csv(SUPPLY).set_index("month")

    d = prices.join(supply, how="inner")
    d["supply"] = d["refined_it"] + d["import_eu"] + d["import_rest"]
    d["imp_share"] = 100 * (d["import_eu"] + d["import_rest"]) / d["supply"]
    d["rest_share"] = 100 * d["import_rest"] / d["supply"]
    d["net_exports"] = d["exports"] - d["imports_total"]
    d["margin"] = d["diesel_IT_no_tax_eur_l"] - d["brent_eur_l"]
    d["diesel_petrol"] = d["diesel_IT_no_tax_eur_l"] - d["benzina_IT_no_tax_eur_l"]
    d["year"] = d.index.str[:4]
    d["cal_month"] = d.index.str[5:7]
    d["t"] = np.arange(len(d)) / 12
    d["post_break"] = (d.index >= BREAK).astype(int)
    d["imp_share_l1"] = d["imp_share"].shift(1)
    d["margin_l1"] = d["margin"].shift(1)
    d["d_margin"] = d["margin"].diff()
    d["d_imp_share"] = d["imp_share"].diff()
    d["d_brent"] = d["brent_eur_l"].diff()
    return d


MODELS = [  # (code, description, formula, variable whose coefficient is reported)
    ("A1", "Margin on import share and Brent", "margin ~ imp_share + brent_eur_l", "imp_share"),
    ("A2", "A1 + trend, post-2022 step, calendar month",
     "margin ~ imp_share + brent_eur_l + t + post_break + C(cal_month)", "imp_share"),
    ("A3", "Non-EU import share instead",
     "margin ~ rest_share + brent_eur_l + t + post_break + C(cal_month)", "rest_share"),
    ("A4", "Net exports (kt) instead",
     "margin ~ net_exports + brent_eur_l + t + post_break + C(cal_month)", "net_exports"),
    ("B1", "Diesel − petrol spread on import share",
     "diesel_petrol ~ imp_share + brent_eur_l + t + post_break + C(cal_month)", "imp_share"),
    ("C1", "Month-on-month changes", "d_margin ~ d_imp_share + d_brent", "d_imp_share"),
    ("G1", "Last month's import share → margin",
     "margin ~ imp_share_l1 + margin_l1 + brent_eur_l + C(cal_month)", "imp_share_l1"),
    ("G2", "Last month's margin → import share (reverse)",
     "imp_share ~ margin_l1 + imp_share_l1 + brent_eur_l + C(cal_month)", "margin_l1"),
]


def run_models(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for code, label, formula, var in MODELS:
        r = smf.ols(formula, data=d).fit(**HAC)
        rows.append({"model": code, "description": label, "variable": var,
                     "coef": r.params[var], "t": r.tvalues[var], "p": r.pvalues[var],
                     "post_break": r.params.get("post_break", np.nan), "r2": r.rsquared, "n": int(r.nobs)})
    return pd.DataFrame(rows)


def predict_recent(d: pd.DataFrame, start: str = "2026-01") -> pd.DataFrame:
    """Fit on months before `start`, predict the margin after it, with and without import share."""
    pre, post = d[d.index < start], d[d.index >= start].copy()
    with_imp = smf.ols("margin ~ imp_share + brent_eur_l + post_break + C(cal_month)", data=pre).fit()
    without = smf.ols("margin ~ brent_eur_l + post_break + C(cal_month)", data=pre).fit()
    post["predicted"] = with_imp.predict(post)
    post["predicted_no_imports"] = without.predict(post)
    post["unexplained"] = post["margin"] - post["predicted"]
    return post


def md_table(df: pd.DataFrame, floatfmt: dict[str, str]) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                cells.append("" if np.isnan(v) else format(v, floatfmt.get(c, "")))
            else:
                cells.append(str(v))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def write_report(d: pd.DataFrame, res: pd.DataFrame, recent: pd.DataFrame) -> None:
    yearly = d.groupby("year").agg(margin=("margin", "mean"), diesel_petrol=("diesel_petrol", "mean"),
                                   imp_share=("imp_share", "mean"), rest_share=("rest_share", "mean"),
                                   net_exports_kt=("net_exports", "sum"), months=("margin", "size")).reset_index()
    rec = recent.reset_index()[["month", "brent_eur_l", "margin", "predicted", "predicted_no_imports",
                                "unexplained", "imp_share", "rest_share", "net_exports"]]
    corr = recent["unexplained"].corr(recent["imp_share"])
    f2 = {c: ".3f" for c in ["margin", "diesel_petrol", "brent_eur_l", "predicted", "predicted_no_imports", "unexplained"]}
    f2 |= {"imp_share": ".1f", "rest_share": ".1f", "net_exports_kt": ".0f", "net_exports": ".0f"}

    text = f"""# Does lower diesel importing explain the Brent ~ diesel IT relation?

Generated by `src/analysis_imports_vs_margin.py` from monthly data {d.index[0]} to {d.index[-1]} ({len(d)} months).

- **Margin** = Italian diesel price without taxes − Brent, EUR/L (monthly mean of weekly prices).
- **Import share** = imports ÷ (refined in Italy for the home market + imports), % of Italian supply (Eurostat, gas oil and diesel).

## By year

{md_table(yearly, f2)}

## Regressions

Standard errors are robust to autocorrelation (Newey-West, 6 lags). `post_break` is a step from {BREAK}.

{md_table(res, {"coef": "+.4f", "t": "+.2f", "p": ".3f", "post_break": "+.3f", "r2": ".2f"})}

## 2026: actual margin vs a model fitted on 2008–2025

{md_table(rec, f2)}

Correlation between the unexplained margin and the import share in these months: {corr:+.2f} ({len(recent)} months).
"""
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(text, encoding="utf-8")


def write_chart(d: pd.DataFrame) -> None:
    rows = d.reset_index()[["month", "margin", "imp_share", "rest_share", "brent_eur_l"]].round(4)
    payload = json.dumps({"rows": rows.to_dict(orient="records"), "break": BREAK}, ensure_ascii=False)
    OUT_HTML.write_text(TEMPLATE.read_text(encoding="utf-8").replace("__PAYLOAD__", payload), encoding="utf-8")


def main() -> None:
    d = build_monthly()
    res = run_models(d)
    recent = predict_recent(d)
    d.drop(columns=["t", "imp_share_l1", "margin_l1", "d_margin", "d_imp_share", "d_brent"]).round(4).to_csv(OUT_CSV)
    write_report(d, res, recent)
    write_chart(d)
    with pd.option_context("display.width", 160):
        print(res.round(4).to_string(index=False))
    print(f"\nWrote {OUT_CSV.relative_to(ROOT)}, {OUT_MD.relative_to(ROOT)}, {OUT_HTML.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
