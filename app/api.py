from contextlib import asynccontextmanager
from threading import Event, Thread
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.broker import publish_pending
from app.db import connect


@asynccontextmanager
async def lifespan(_):
    stop = Event()
    publisher = Thread(target=publish_pending, args=(stop,), daemon=True)
    publisher.start()
    try:
        yield
    finally:
        stop.set()
        publisher.join(timeout=8)


app = FastAPI(lifespan=lifespan, openapi_url=None)


class Selection(BaseModel):
    user_id: int


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/profiles")
def profiles():
    with connect() as db:
        return [row["user_id"] for row in db.execute("SELECT user_id FROM profiles ORDER BY user_id")]


@app.post("/requests", status_code=202)
def create_request(selection: Selection):
    with connect() as db:
        row = db.execute("""
            INSERT INTO recommendation_requests (request_id, user_id)
            SELECT %s, user_id FROM profiles WHERE user_id = %s
            RETURNING request_id
        """, (uuid4(), selection.user_id)).fetchone()
        if row is None:
            raise HTTPException(404, "Профиль не найден")
        return row


@app.get("/requests")
def request_history(user_id: int):
    with connect() as db:
        return db.execute("""
            SELECT request_id, created_at FROM recommendation_requests
            WHERE user_id = %s ORDER BY created_at DESC LIMIT 25
        """, (user_id,)).fetchall()


@app.get("/requests/{request_id}")
def request_result(request_id: UUID):
    with connect() as db:
        row = db.execute("""
            SELECT status FROM recommendation_requests WHERE request_id = %s
        """, (request_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Запрос не найден")
        row["tracks"] = []
        if row["status"] == "completed":
            row["tracks"] = db.execute("""
                SELECT t.name, t.artists
                FROM recommendations r JOIN tracks t USING (track_id)
                WHERE r.request_id = %s ORDER BY r.position
            """, (request_id,)).fetchall()
        return row
