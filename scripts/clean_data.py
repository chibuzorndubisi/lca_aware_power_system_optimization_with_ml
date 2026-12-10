import pandas as pd
from pathlib import Path

RAW, OUT = Path("data/raw"), Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)

def load_demand(year):
    df = pd.read_csv(RAW / f"neso_demand_{year}.csv")
    date = pd.to_datetime(df["SETTLEMENT_DATE"], format="mixed", dayfirst=True)
    midnight = date.dt.tz_localize("Europe/London").dt.tz_convert("UTC")
    t = midnight + pd.to_timedelta((df["SETTLEMENT_PERIOD"] - 1) * 30, unit="min")
    return pd.Series(df["ND"].values, index=t, name="demand_MW")

def load_ninja(path, columns):
    # columns: {name in file: name we want}
    with open(path) as f:
        skip = next(i for i, line in enumerate(f) if line.startswith("time"))
    df = pd.read_csv(path, skiprows=skip, index_col=0, parse_dates=True)
    df = df[list(columns)].rename(columns=columns)
    df.index = pd.to_datetime(df.index, utc=True)
    return df

onshore = load_ninja(RAW / "gb_wind_onshore_merra_2.csv",
                     {"NATIONAL": "wind_onshore_cf"})
offshore = load_ninja(RAW / "gb_wind_offshore_merra_2.csv",
                      {"NATIONAL": "wind_offshore_cf"})
solar = load_ninja(RAW / "gb_pv_merra_2.csv",
                   {"NATIONAL": "solar_cf"})

CF_COLS = ["wind_onshore_cf", "wind_offshore_cf", "solar_cf"]

for year in range(2010, 2020):
    d = load_demand(year)
    df = pd.concat([d, onshore, offshore, solar], axis=1)
    df = df[df.index.year == year].resample("3h").mean()
    assert df.isna().sum().sum() == 0, f"gaps in {year}"
    assert df[CF_COLS].stack().between(0, 1).all()
    df.to_csv(OUT / f"gb_3h_{year}.csv", index_label="time_utc")
    print(year, len(df), df.mean().round(3).to_dict())