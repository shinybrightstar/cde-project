with source as (
    select * from {{ source('gsheets', 'courier_shifts_incentives') }}
    where {{ latest_snapshot_only(source('gsheets', 'courier_shifts_incentives')) }}
),

cleaned as (
    select
        {{ clean_upper('shift_id') }} as shift_id,
        {{ clean_id('courier_id') }} as courier_id,
        {{ clean_city('city') }} as city,
        {{ clean_lower('vehicle_type') }} as vehicle_type,
        {{ to_timestamp_utc('shift_start_ts') }} as shift_start_at,
        {{ to_timestamp_utc('shift_end_ts') }} as shift_end_raw,
        {{ to_number('base_hourly_rate') }} as base_hourly_rate,
        {{ to_number('peak_bonus_per_order') }} as peak_bonus_per_order,
        {{ raw_metadata() }}
    from source
),

fixed as (
    select
        *,
        -- An overnight shift typed with the start date (e.g. 19:00 -> 03:00 same day) ends the next day.
        case
            when shift_end_raw <= shift_start_at then {{ dbt.dateadd('day', 1, 'shift_end_raw') }}
            else shift_end_raw
        end as shift_end_at
    from cleaned
)

select
    shift_id, courier_id, city, vehicle_type, shift_start_at, shift_end_at,
    {{ dbt.datediff('shift_start_at', 'shift_end_at', 'minute') }} / 60.0 as shift_hours,
    base_hourly_rate, peak_bonus_per_order,
    _batch_id, _ingested_at, _source_object, _lake_file
from fixed
where shift_id is not null
{{ dedupe('shift_id', '_ingested_at desc') }}
