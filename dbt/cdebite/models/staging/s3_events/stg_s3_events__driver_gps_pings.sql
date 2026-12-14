{#-
  Courier GPS pings. Duplicates come in two forms:
  * the same ping_id landed twice (re-sent partition);
  * the same reading re-sent with a NEW ping_id (same courier, timestamp and position).
-#}
with source as (
    select * from {{ source('s3_events', 'driver_gps_pings') }}
),

cleaned as (
    select
        {{ clean_id('ping_id') }} as ping_id,
        {{ clean_id('courier_id') }} as courier_id,
        {{ clean_id('order_id') }} as order_id,
        {{ to_timestamp_utc('ping_timestamp') }} as pinged_at,
        {{ to_timestamp_utc('received_at') }} as received_at,
        {{ to_double('latitude') }} as latitude,
        {{ to_double('longitude') }} as longitude,
        {{ to_double('speed_kmh') }} as speed_kmh,
        {{ to_double('heading_deg') }} as heading_deg,
        {{ to_double('accuracy_m') }} as accuracy_m,
        {{ clean_lower('courier_status') }} as courier_status,
        {{ to_int('battery_pct') }} as battery_pct,
        {{ raw_metadata() }}
    from source
),

unique_ids as (
    select * from cleaned
    where ping_id is not null
    {{ dedupe('ping_id', '_ingested_at desc') }}
)

select
    *,
    {{ dbt.datediff('pinged_at', 'received_at', 'second') }} as receive_lag_seconds,
    latitude between -90 and 90 and longitude between -180 and 180 and latitude <> 0 as is_valid_position
from unique_ids
{{ dedupe('courier_id, pinged_at, latitude, longitude', 'received_at, ping_id') }}
