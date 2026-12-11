import os
import fastf1
from dotenv import load_dotenv
import pandas as pd

os.makedirs("cache",exist_ok=True)
fastf1.Cache.enable_cache('cache')

load_dotenv()

AZURE_OPTS = {
    "account_name": "f1storagedatalake",
    "account_key": os.getenv("AZURE_STORAGE_KEY")
}
seasons = [2018,2019,2020,2021,2022,2023,2024]


def save_to_lake(df, table, season, race, session_type):
    df = pd.DataFrame(df).copy()

    for col in df.select_dtypes("timedelta64[ns]").columns:
        df[col] = df[col].dt.total_seconds()

    path = (
        f"abfs://raw/{table}/season={season}/race={race}/session={session_type}/data.parquet"
    )

    df.to_parquet(path, index=False, storage_options=AZURE_OPTS)

if __name__ == "__main__":
    for year in seasons:
        schedule = fastf1.get_event_schedule(year,include_testing=False)

        for _, event in schedule.iterrows():
            round_num = event['RoundNumber']
            event_name = event['EventName']
            print(f"Processing Round {round_num:02d}: {event_name}...")

            try: 
                # QUALIFYING
                # raw/results/season=2024/race=belgian/session=Q/
                session = fastf1.get_session(year,round_num,'Q')
                session.load(telemetry=False,weather=False,laps=False)
                save_to_lake(session.results, "results", year, event_name, "Q")



            # RACE
            # raw/results/season=2024/race=belgian/session=R/
            # raw/weather/season=2024/race=belgian/session=R/        (time, air_temp, track_temp, rainfall...)
            # raw/laps/season=2024/race=belgian/session=R/           (driver, lap, lap_time, compound...)
            # raw/car_telemetry/season=2024/race=belgian/session=R/  (time, driver, speed, gear...)
            # raw/position/season=2024/race=belgian/session=R/       (time, driver, x, y, z)