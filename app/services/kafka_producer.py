import json

import structlog
from confluent_kafka import Producer, KafkaException

from app.config import settings

logger = structlog.get_logger()

_producer: Producer | None = None


def _get_producer() -> Producer:
    global _producer
    if _producer is None:
        _producer = Producer({"bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS})
    return _producer


def _delivery_report(err, msg):
    if err:
        logger.error("Kafka delivery failed", error=str(err), topic=msg.topic())
    else:
        logger.info(
            "Kafka message delivered",
            topic=msg.topic(),
            partition=msg.partition(),
            offset=msg.offset(),
        )


def produce(topic: str, data: dict) -> None:
    try:
        producer = _get_producer()
        producer.produce(
            topic,
            value=json.dumps(data).encode("utf-8"),
            callback=_delivery_report,
        )
        producer.poll(0)
    except KafkaException as e:
        logger.error("Failed to produce Kafka message", topic=topic, error=str(e))
    except Exception as e:
        logger.error("Unexpected error producing Kafka message", topic=topic, error=str(e))
