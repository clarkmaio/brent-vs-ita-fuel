# brent-vs-ita-fuel
Comparison between brent and ita fuel (without tax)

## Getting started

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/generate_csv.py
python src/generate_crossfilter_chart.py
```

This writes `benzina_diesel_brent_IT.csv` with the full history up to the latest data, then rebuilds `timeseries_scatter_crossfilter.html` from it. For the CSV, use `--end YYYY-MM-DD` to stop at a date and `-o file.csv` to write elsewhere.

## Data

`benzina_diesel_brent_IT.csv` is built by `src/generate_csv.py` from:

- [EU Weekly Oil Bulletin](https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en) price history, Italy, prices without taxes (EUR/1000 L → EUR/L)
- FRED [`DCOILBRENTEU`](https://fred.stlouisfed.org/series/DCOILBRENTEU) (Brent, USD/barrel) and [`DEXUSEU`](https://fred.stlouisfed.org/series/DEXUSEU) (USD per EUR)

`brent_eur_l = brent_usd_barrel / eurusd_rate / 158.987`. Weeks with no FRED value on the bulletin date are dropped.
