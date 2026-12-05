import os
from contextlib import closing

import pendulum
import psycopg2
from airflow.decorators import dag, task


@dag(start_date=pendulum.datetime(2025, 1, 1, tz="UTC"),
     schedule="*/5 * * * *", catchup=False, max_active_runs=1)
def refresh_music_metrics():
    @task
    def refresh():
        with closing(psycopg2.connect(os.environ["DATABASE_URL"])) as db, db, db.cursor() as cursor:
            cursor.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY daily_profile_metrics")

    refresh()


refresh_music_metrics()
