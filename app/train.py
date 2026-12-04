import ast
import csv
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix

from app.db import connect
from app.model import IALSModel


def prepare():
    with Path("data/music_dataset.csv").open(encoding="utf-8-sig", newline="") as file:
        pairs = [(int(row["userId"]), int(row["trackId"])) for row in csv.DictReader(file)]
    users, user_index = np.unique([user for user, _ in pairs], return_inverse=True)
    tracks, track_index = np.unique([track for _, track in pairs], return_inverse=True)
    history = csr_matrix((np.ones(len(pairs)), (user_index, track_index)), shape=(len(users), len(tracks)))
    model = IALSModel().fit(history, 8)
    np.savez_compressed(
        "/models/model.npz", users=model.users, items=model.items,
        user_ids=users, track_ids=tracks, history=history.indices, indptr=history.indptr,
    )

    with connect() as db, db.cursor() as cursor:
        if cursor.execute("SELECT 1 FROM profiles LIMIT 1").fetchone():
            return
        with Path("data/tracks_info.csv").open(encoding="utf-8-sig", newline="") as file:
            with cursor.copy("COPY tracks (track_id, name, artists) FROM STDIN") as copy:
                for row in csv.DictReader(file):
                    artists = row["artists"]
                    if artists.startswith("["):
                        artists = ", ".join(ast.literal_eval(artists))
                    copy.write_row((int(row["id"]), row["name"], artists))
        cursor.executemany("INSERT INTO profiles (user_id) VALUES (%s)", [(int(user),) for user in users])


if __name__ == "__main__":
    prepare()
