# Kafka Event Producers and Consumers

from src.events.kafka_producer import (
    publish_event,
    publish_event_async,
    publish_intro_request,
    publish_decision,
    publish_audit,
    publish_opt_in_reply,
    publish_vote,
    close_producer,
)

from src.events.kafka_consumer import (
    EventConsumer,
    EventHandler,
    create_swarm_consumer,
)

from src.events.series_consumer import (
    SeriesKafkaConsumer,
    SeriesEventHandler,
    AsyncSeriesEventHandler,
    SeriesHandler,
    create_series_message_consumer,
)

__all__ = [
    # Producer functions
    "publish_event",
    "publish_event_async",
    "publish_intro_request",
    "publish_decision",
    "publish_audit",
    "publish_opt_in_reply",
    "publish_vote",
    "close_producer",
    # Internal consumer classes
    "EventConsumer",
    "EventHandler",
    "create_swarm_consumer",
    # Series consumer classes
    "SeriesKafkaConsumer",
    "SeriesEventHandler",
    "AsyncSeriesEventHandler",
    "SeriesHandler",
    "create_series_message_consumer",
]
