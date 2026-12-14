with source as (
    select * from {{ source('supabase', 'couriers') }}
),

cleaned as (
    select
        {{ clean_id('courier_id') }} as courier_id,
        {{ clean_text('full_name') }} as full_name,
        nullif({{ regex_replace_all('phone_number', '[^0-9+]', '') }}, '') as phone_number,
        {{ clean_city('city') }} as city,
        {{ clean_lower('vehicle_type') }} as vehicle_type,
        {{ to_timestamp_utc('created_at') }} as created_at,
        {{ raw_metadata() }}
    from source
)

select * from cleaned
where courier_id is not null
{{ dedupe('courier_id', '_ingested_at desc, created_at desc nulls last') }}
