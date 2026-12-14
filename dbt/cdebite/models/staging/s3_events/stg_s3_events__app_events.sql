{#- One row per event_id. arrival_delay_minutes = how long after the event it reached the source bucket (late data). -#}
with source as (
    select * from {{ source('s3_events', 'app_events') }}
),

cleaned as (
    select
        {{ clean_id('event_id') }} as event_id,
        {{ clean_id('session_id') }} as session_id,
        {{ clean_id('user_id') }} as user_id,
        {{ clean_id('order_id') }} as order_id,
        {{ clean_id('restaurant_id') }} as restaurant_id,
        {{ clean_lower('event_name') }} as event_name,
        {{ to_timestamp_utc('event_timestamp') }} as event_at,
        {{ to_timestamp_utc('ingested_at') }} as source_ingested_at,
        {{ clean_upper('promo_code') }} as promo_code,
        {{ clean_lower('device_platform') }} as device_platform,
        {{ clean_text('app_version') }} as app_version,
        {{ clean_city('city') }} as city,
        event_properties as event_properties_json,
        {{ json_text('event_properties', 'screen') }} as screen,
        {{ to_number(json_text('event_properties', 'order_total')) }} as order_total,
        {{ to_int(json_text('event_properties', 'items_in_cart')) }} as items_in_cart,
        {{ raw_metadata() }}
    from source
)

select
    *,
    cast(event_at as date) as event_date,
    {{ dbt.datediff('event_at', 'source_ingested_at', 'minute') }} as arrival_delay_minutes
from cleaned
where event_id is not null
{{ dedupe('event_id', '_ingested_at desc') }}
