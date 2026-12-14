{{
  config(
    materialized='incremental',
    unique_key='event_id',
    on_schema_change='append_new_columns'
  )
}}
{#-
  Grain: one row per app event. Incremental: each run only re-processes events ingested
  within the lookback window, so late-arriving partitions are merged without a full rebuild.
-#}
select
    event_id,
    session_id,
    user_id,
    order_id,
    restaurant_id,
    event_name,
    event_at,
    event_date,
    {{ to_lisbon_time('event_at') }} as event_at_local,
    promo_code,
    device_platform,
    app_version,
    city,
    screen,
    order_total,
    items_in_cart,
    arrival_delay_minutes,
    _ingested_at
from {{ ref('stg_s3_events__app_events') }}
{% if is_incremental() %}
    where _ingested_at >= (
        select {{ dbt.dateadd('day', -var('incremental_lookback_days'), 'max(_ingested_at)') }} from {{ this }}
    )
{% endif %}
