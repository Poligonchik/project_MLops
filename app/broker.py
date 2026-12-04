import json
import logging
import os

from confluent_kafka import KafkaException, Producer
from psycopg import OperationalError

from app.db import connect

BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
TOPIC = "recommendation_requests"

logger = logging.getLogger(__name__)


def send_request(producer, request_id):
    delivery = []
    producer.produce(
        TOPIC, key=str(request_id), value=json.dumps({"request_id": str(request_id)}),
        on_delivery=lambda error, _: delivery.append(error),
    )
    return producer.flush(6) == 0 and delivery == [None]


def publish_pending(stop):
    producer = Producer({
        "bootstrap.servers": BOOTSTRAP_SERVERS,
        "enable.idempotence": True,
        "message.timeout.ms": 5000,
    })
    while not stop.is_set():
        try:
            with connect() as db:
                row = db.execute("""
                    SELECT request_id FROM recommendation_requests
                    WHERE published_at IS NULL
                    ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED
                """).fetchone()
                if row:
                    request_id = row["request_id"]
                    if send_request(producer, request_id):
                        db.execute("""
                            UPDATE recommendation_requests SET published_at = clock_timestamp()
                            WHERE request_id = %s
                        """, (request_id,))
                        logger.info("Published request %s", request_id)
                        continue
                    logger.warning("Kafka did not acknowledge request %s", request_id)
        except (OperationalError, KafkaException):
            logger.exception("Could not publish recommendation request; retrying")
        stop.wait(0.5)
