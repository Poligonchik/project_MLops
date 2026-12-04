import os
from datetime import datetime

import requests
import streamlit as st

API = os.environ["API_URL"]


def call(path, method="GET", **kwargs):
    response = requests.request(method, f"{API}{path}", timeout=5, **kwargs)
    response.raise_for_status()
    return response.json()


@st.fragment(run_every=2)
def recommendations(user_id):
    key = f"request-{user_id}"
    if st.button("Подобрать треки"):
        result = call("/requests", method="POST", json={"user_id": user_id})
        st.session_state[key] = result["request_id"]

    history = call("/requests", params={"user_id": user_id})
    if not history:
        st.write("Подборок пока нет.")
        return

    labels = {
        row["request_id"]: datetime.fromisoformat(row["created_at"]).strftime("%d.%m %H:%M:%S")
        + " · " + row["request_id"][:8]
        for row in history
    }
    selected = st.selectbox("История подборок", list(labels), format_func=labels.get, key=key)
    result = call(f"/requests/{selected}")
    if result["status"] == "queued":
        st.write("Готовим подборку…")
        return

    for position, track in enumerate(result["tracks"], start=1):
        st.text(f'{position}. {track["name"]} · {track["artists"]}')


st.title("Персональные рекомендации треков")
profile = st.selectbox("Демопрофиль", call("/profiles"))
recommendations(profile)
