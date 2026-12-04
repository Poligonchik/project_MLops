import json
from contextlib import closing
from uuid import UUID

from confluent_kafka import Consumer, KafkaException

from app.broker import BOOTSTRAP_SERVERS, TOPIC
from app.db import connect
from app.model import TrackRecommender

def process_request(request_id, model):
    with connect() as db:
        request = db.execute("""
            SELECT user_id, status FROM recommendation_requests
            WHERE request_id = %s FOR UPDATE
        """, (request_id,)).fetchone()
        if not request or request["status"] != "queued":
            return
        ranking = model.recommend(request["user_id"])
        with db.cursor() as cursor:
            cursor.executemany("""
                INSERT INTO recommendations (request_id, track_id, position, score)
                VALUES (%s, %s, %s, %s)
            """, [(request_id, track_id, position, score)
                  for position, (track_id, score) in enumerate(ranking, start=1)])
        db.execute("""
            UPDATE recommendation_requests SET status = 'completed'
            WHERE request_id = %s
        """, (request_id,))


def run():
    model = TrackRecommender("/models/model.npz")
    consumer = Consumer({
        "bootstrap.servers": BOOTSTRAP_SERVERS, "group.id": "music-inference",
        "auto.offset.reset": "earliest", "enable.auto.commit": False,
    })
    consumer.subscribe([TOPIC])
    with closing(consumer):
        while True:
            message = consumer.poll(1)
            if message is None:
                continue
            if message.error():
                raise KafkaException(message.error())
            request_id = UUID(json.loads(message.value())["request_id"])
            process_request(request_id, model)
            consumer.commit(message=message, asynchronous=False)


if __name__ == "__main__":
    run()
