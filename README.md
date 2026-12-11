# brent-vs-ita-fuel
Comparison between brent and ita fuel (without tax)

## Getting started

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/generate_csv.py
python src/generate_crossfilter_chart.py
python src/generate_diesel_supply.py
python src/generate_diesel_supply_chart.py
python src/analysis_imports_vs_margin.py
```

The first two write `data/benzina_diesel_brent_IT.csv` with the full history up to the latest data and rebuild `plot/timeseries_scatter_crossfilter.html` from it. The last two write `data/italy_diesel_supply.csv` and build `plot/italy_diesel_supply.html`. The analysis script writes `data/monthly_margin_supply.csv`, [analysis/imports_vs_margin.md](analysis/imports_vs_margin.md) and `plot/imports_vs_margin.html`. For the CSV, use `--end YYYY-MM-DD` to stop at a date and `-o file.csv` to write elsewhere.

## Data

| File | Content | Frequency |
|---|---|---|
| [data/benzina_diesel_brent_IT.csv](data/benzina_diesel_brent_IT.csv) ([raw](https://raw.githubusercontent.com/clarkmaio/brent-vs-ita-fuel/main/data/benzina_diesel_brent_IT.csv)) | Italian petrol and diesel prices without taxes, Brent, EUR/USD | Weekly, from 2005 |
| [data/italy_diesel_supply.csv](data/italy_diesel_supply.csv) ([raw](https://raw.githubusercontent.com/clarkmaio/brent-vs-ita-fuel/main/data/italy_diesel_supply.csv)) | Gas oil and diesel supplied in Italy: refined in Italy, imported from the EU, imported from the rest of the world | Monthly, from 2008 |

[data/benzina_diesel_brent_IT.csv](data/benzina_diesel_brent_IT.csv) is built by `src/generate_csv.py` from:

- [EU Weekly Oil Bulletin](https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en) price history, Italy, prices without taxes (EUR/1000 L → EUR/L)
- FRED [`DCOILBRENTEU`](https://fred.stlouisfed.org/series/DCOILBRENTEU) (Brent, USD/barrel) and [`DEXUSEU`](https://fred.stlouisfed.org/series/DEXUSEU) (USD per EUR)

`brent_eur_l = brent_usd_barrel / eurusd_rate / 158.987`. Weeks with no FRED value on the bulletin date are dropped.

[data/italy_diesel_supply.csv](data/italy_diesel_supply.csv) is built by `src/generate_diesel_supply.py` from Eurostat monthly oil statistics for Italy, gas oil and diesel (`O4671`; use `--siec O46711` for road diesel only):

- [`nrg_cb_oilm`](https://ec.europa.eu/eurostat/databrowser/view/nrg_cb_oilm/default/table) for refinery output, exports and consumption (gross inland deliveries)
- [`nrg_ti_oilm`](https://ec.europa.eu/eurostat/databrowser/view/nrg_ti_oilm/default/table) for imports by country of origin

`refined_it = refinery output − exports`, `import_eu` is the sum over the 27 current EU members, `import_rest = total imports − import_eu`. All values are thousand tonnes per month.
