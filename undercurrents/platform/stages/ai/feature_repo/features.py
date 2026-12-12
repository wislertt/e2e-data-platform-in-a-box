"""One feature view for the stage 4 smoke workload, read from the Redis online store."""

from datetime import timedelta

from feast import Entity, FeatureView, Field, FileSource, ValueType
from feast.types import Float32, Int64

# typed up front, since inferring them would read the source, which the smoke workload never writes
card = Entity(name="card", join_keys=["card_id"], value_type=ValueType.INT64)

card_features = FeatureView(
    name="card_features",
    entities=[card],
    ttl=timedelta(days=1),
    schema=[
        Field(name="card_id", dtype=Int64),
        Field(name="amount_1d", dtype=Float32),
    ],
    source=FileSource(
        path="/tmp/card_features.parquet", timestamp_field="event_timestamp"
    ),
)
