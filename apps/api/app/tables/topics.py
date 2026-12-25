"""Look into Kafka: which topics there are, and some messages of one. And create a topic."""

from confluent_kafka import Consumer, KafkaException, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic

_WAIT = 5  # seconds


class KafkaDown(Exception):
    pass


class Topics:
    def __init__(self, bootstrap: str) -> None:
        self._settings = {
            "bootstrap.servers": bootstrap,
            "group.id": "data-platform-flink-preview",  # required by the client; nothing is saved in it
            "enable.auto.commit": False,
            "log_level": 0,
        }

    def names(self) -> list[str]:
        """Without Kafka's own topics, whose names start with two underscores."""
        with self._consumer() as consumer:
            return sorted(name for name in consumer.list_topics(timeout=_WAIT).topics if not name.startswith("__"))

    def newest(self, topic: str, count: int = 50) -> list[bytes]:
        """About `count` of the newest messages, from all partitions."""
        with self._consumer() as consumer:
            partitions = consumer.list_topics(topic, timeout=_WAIT).topics[topic].partitions
            if not partitions:
                raise LookupError(topic)
            each = max(1, count // len(partitions))
            starts, expected = [], 0
            for number in partitions:
                low, high = consumer.get_watermark_offsets(TopicPartition(topic, number), timeout=_WAIT)
                start = max(low, high - each)
                expected += high - start
                starts.append(TopicPartition(topic, number, start))
            consumer.assign(starts)
            messages = consumer.consume(expected, timeout=_WAIT) if expected else []
            return [message.value() for message in messages if not message.error() and message.value()]

    def create(self, topic: str, partitions: int, replication: int, latest_only: bool) -> None:
        """`latest_only`: Kafka may drop a message when a newer one has the same key."""
        config = {"cleanup.policy": "compact"} if latest_only else {}
        admin = AdminClient({"bootstrap.servers": self._settings["bootstrap.servers"], "log_level": 0})
        new = NewTopic(topic, num_partitions=partitions, replication_factor=replication, config=config)
        try:
            admin.create_topics([new], request_timeout=_WAIT)[topic].result(_WAIT * 2)
        except KafkaException as error:
            raise KafkaDown(f"Kafka could not create the topic: {error.args[0].str()}") from error

    def _consumer(self) -> "_Open":
        return _Open(self._settings)


class _Open:
    """A consumer that is always closed, and one kind of error for "Kafka does not answer"."""

    def __init__(self, settings: dict) -> None:
        self._consumer = Consumer(settings)

    def __enter__(self) -> Consumer:
        return self._consumer

    def __exit__(self, _kind: type | None, error: BaseException | None, _trace: object) -> None:
        self._consumer.close()
        if isinstance(error, KafkaException):
            raise KafkaDown("Kafka does not answer") from error
