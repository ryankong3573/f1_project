import os
import fastf1

os.makedirs("cache",exist_ok=True)
fastf1.Cache.enable_cache('cache')


if __name__ == "__main__":
    # for season in 2018..2024
        # for each event in the schedule
            # if already saved -> skip

            # QUALIFYING
            # raw/results/season=2024/race=belgian/session=Q/

            # RACE
            # raw/results/season=2024/race=belgian/session=R/
            # raw/weather/season=2024/race=belgian/session=R/        (time, air_temp, track_temp, rainfall...)
            # raw/laps/season=2024/race=belgian/session=R/           (driver, lap, lap_time, compound...)
            # raw/car_telemetry/season=2024/race=belgian/session=R/  (time, driver, speed, gear...)
            # raw/position/season=2024/race=belgian/session=R/       (time, driver, x, y, z)