"""Look into Kafka: which topics there are, and some messages of one. And create a topic."""

from confluent_kafka import Consumer, KafkaError, KafkaException, TopicPartition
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

    def ends(self, topics: set[str]) -> dict[str, dict[int, int]]:
        """Where the next message of each partition of each topic will be."""
        with self._consumer() as consumer:
            return {
                topic: {
                    number: consumer.get_watermark_offsets(TopicPartition(topic, number), timeout=_WAIT)[1]
                    for number in consumer.list_topics(topic, timeout=_WAIT).topics[topic].partitions
                }
                for topic in topics
            }

    def create(self, topic: str, partitions: int, replication: int, latest_only: bool) -> None:
        """`latest_only`: Kafka may drop a message when a newer one has the same key."""
        config = {"cleanup.policy": "compact"} if latest_only else {}
        new = NewTopic(topic, num_partitions=partitions, replication_factor=replication, config=config)
        admin = self._admin()  # as long as it is waited for, or Kafka's client gives up
        try:
            admin.create_topics([new], request_timeout=_WAIT)[topic].result(_WAIT * 2)
        except KafkaException as error:
            raise KafkaDown(f"Kafka could not create the topic: {error.args[0].str()}") from error

    def delete(self, topics: list[str]) -> None:
        """A topic that is not there is fine."""
        admin = self._admin()
        for deleted in admin.delete_topics(topics, request_timeout=_WAIT).values():
            try:
                deleted.result(_WAIT * 2)
            except KafkaException as error:
                if error.args[0].code() != KafkaError.UNKNOWN_TOPIC_OR_PART:
                    raise KafkaDown(f"Kafka could not delete a topic: {error.args[0].str()}") from error

    def everything(self, topic: str, most: int) -> list[tuple[bytes | None, bytes | None]] | None:
        """All messages of a topic with one partition, as key and value. None if there are more than `most`."""
        with self._consumer() as consumer:
            low, high = consumer.get_watermark_offsets(TopicPartition(topic, 0), timeout=_WAIT)
            if high - low > most:
                return None
            consumer.assign([TopicPartition(topic, 0, low)])
            found: list[tuple[bytes | None, bytes | None]] = []
            while len(found) < high - low:
                messages = consumer.consume(min(10_000, high - low - len(found)), timeout=_WAIT)
                if not messages:
                    raise KafkaDown("Kafka did not give all messages")
                found += [(message.key(), message.value()) for message in messages if not message.error()]
            return found

    def _admin(self) -> AdminClient:
        return AdminClient({"bootstrap.servers": self._settings["bootstrap.servers"], "log_level": 0})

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
