# French Electricity Consumption Forecast

Hourly forecast of national electricity consumption in France, with prediction intervals, a 7-day volume simulation and an Excel report with live formulas.

![Python](https://img.shields.io/badge/Python-3.10+-blue) ![scikit-learn](https://img.shields.io/badge/scikit--learn-GradientBoosting-F7931E)

## Goal

Anticipating consumption is the basis of energy purchasing and production planning. This project builds a simple, transparent forecasting baseline on public data and measures honestly how much a model adds over a naive reference.

## Data

Public national consumption series from RTE (eCO2mix), published on the ODRE open-data portal under an open licence. The script downloads the data since 2022 and aggregates it to hourly values.

## Method

1. **Features**: hour, day of week, month, day of year, consumption 24 h and 168 h earlier, rolling 24 h mean.
2. **Split**: the last 90 days are held out as the test period; training uses everything before.
3. **Baseline**: same hour one week earlier.
4. **Model**: gradient boosting regressor (300 trees, depth 4).
5. **Intervals**: two quantile regressors (5 % and 95 %) give a 90 % prediction interval.
6. **Volume simulation**: a Monte-Carlo draw (10,000 runs) adds resampled model residuals to the first 168 forecast hours to estimate the distribution of energy over seven days.
7. **Report**: an Excel workbook with actuals, forecasts, bounds and error formulas.

## Results on the 90-day test period

| Metric | Value |
|---|---:|
| MAPE, naive baseline (same hour last week) | 3.36 % |
| MAPE, gradient boosting model | 1.69 % |
| Relative error reduction | about 50 % |
| Share of actuals inside the 90 % interval | 88.2 % |

The interval is slightly too narrow (88.2 % observed against 90 % targeted).

The 7-day volume range from the Monte-Carlo step (about 7,300 to 7,350 GWh between the 10th and 90th percentiles) is **too narrow to be trusted**: it resamples residuals independently, whereas real forecast errors are correlated from one hour to the next. Block bootstrapping the residuals is the first fix.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python prevision_conso.py            # downloads the data and produces prevision_conso.xlsx
python prevision_conso.py --demo     # synthetic data, to test the code without a network
```

## Limitations and next steps

- No weather inputs (temperature is the main driver of French consumption).
- Public holidays and school holidays are not modelled.
- Add walk-forward validation instead of a single 90-day split.
- Correlation-aware uncertainty (block bootstrap) for the volume simulation.

## Author

Thierry Célestin Légué Doho: [GitHub](https://github.com/Thierry-Celestin)
