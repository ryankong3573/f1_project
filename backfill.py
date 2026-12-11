import os
import fastf1
from dotenv import load_dotenv
import pandas as pd
import time
import adlfs
from multiprocessing import Process

os.makedirs("cache",exist_ok=True)
fastf1.Cache.enable_cache('cache')

load_dotenv()

AZURE_OPTS = {
    "account_name": "f1storagedatalake",
    "account_key": os.getenv("AZURE_STORAGE_KEY")
}
fs = adlfs.AzureBlobFileSystem(**AZURE_OPTS)


seasons = [2018,2019,2020,2021,2022,2023,2024]


def save_to_lake(df, table, year, event_name, session_type):
    
    df = pd.DataFrame(df).copy()

    for col in df.select_dtypes("timedelta64[ns]").columns:
        df[col] = df[col].dt.total_seconds()

    path = (
        f"abfs://raw/{table}/season={year}/race={event_name}/session={session_type}/data.parquet"
    )

    df.to_parquet(path, index=False, storage_options=AZURE_OPTS)

def stack_drivers(data):
    return pd.concat(
        [df.assign(DriverNumber=drv) for drv, df in data.items()],
        ignore_index=True,
    )

import os
import time
import unicodedata
from multiprocessing import Process

import adlfs
import fastf1
import pandas as pd
from dotenv import load_dotenv

os.makedirs("cache", exist_ok=True)
fastf1.Cache.enable_cache("cache")

load_dotenv()

AZURE_OPTS = {
    "account_name": "f1storagedatalake",
    "account_key": os.getenv("AZURE_STORAGE_KEY"),
}

assert AZURE_OPTS["account_key"], "AZURE_STORAGE_KEY not set"

fs = adlfs.AzureBlobFileSystem(**AZURE_OPTS)

SEASONS = [2018, 2019, 2020, 2021, 2022, 2023, 2024]
TIMEOUT = 600  # seconds allowed per race before it counts as stuck
RETRIES = 3


def race_slug(event_name):
    name = unicodedata.normalize("NFKD", event_name).encode("ascii", "ignore").decode()
    return name.lower().replace(" grand prix", "").replace(" ", "_")


def save_to_lake(df, table, year, event_name, session_type):
    df = pd.DataFrame(df).copy()

    for col in df.select_dtypes("timedelta64[ns]").columns:
        df[col] = df[col].dt.total_seconds()

    path = (
        f"abfs://raw/{table}/season={year}/race={event_name}"
        f"/session={session_type}/data.parquet"
    )
    df.to_parquet(path, index=False, storage_options=AZURE_OPTS)


def stack_drivers(data):
    return pd.concat(
        [df.assign(DriverNumber=drv) for drv, df in data.items()],
        ignore_index=True,
    )


def process_race(year, round_num, event_name):
    try:
        # QUALIFYING
        session = fastf1.get_session(year, round_num, "Q")
        session.load(telemetry=False, weather=False, laps=False)
        save_to_lake(session.results, "results", year, event_name, "Q")

        # RACE
        session = fastf1.get_session(year, round_num, "R")
        session.load()

        save_to_lake(session.results, "results", year, event_name, "R")
        save_to_lake(session.weather_data, "weather", year, event_name, "R")
        save_to_lake(session.laps, "laps", year, event_name, "R")
        save_to_lake(stack_drivers(session.car_data), "car_telemetry", year, event_name, "R")
        # position is saved LAST: its file existing means the race is complete
        save_to_lake(stack_drivers(session.pos_data), "position", year, event_name, "R")

        print(f"Done {year} {event_name}")

    except Exception as e:
        print(f"Failed on Round {round_num} ({event_name}): {e}")


if __name__ == "__main__":
    for year in seasons:
        schedule = fastf1.get_event_schedule(year,include_testing=False)

        for _, event in schedule.iterrows():
            round_num = event['RoundNumber']
            event_name = event['EventName']
            event_name = event_name.lower().replace(" grand prix", "").replace(" ", "_")
            print(f"Processing Round {round_num:02d}: {event_name}...")

            done_path = f"raw/position/season={year}/race={event_name}/session=R/data.parquet"
            if fs.exists(done_path):
                print(f"Skipping {year} {event_name}")
                continue

            for attempt in range(RETRIES):
                p = Process(target=process_race, args=(year, round_num, event_name))
                p.start()
                p.join(timeout=TIMEOUT)

                #retry processing race if stuck for than 5 minutes (3 times)
                if p.is_alive():
                    p.terminate()
                    p.join()
                    print(f"Timed out ({attempt}/{RETRIES}) on {year} {event_name}")
                    continue

                break

            time.sleep(5)  #FastF1's rate limit