with source as (
    select * from {{ source('supabase', 'restaurants') }}
),

cleaned as (
    select
        {{ clean_id('restaurant_id') }} as restaurant_id,
        {{ clean_text('restaurant_name') }} as restaurant_name,
        {{ initcap_portable(clean_lower('cuisine_type')) }} as cuisine_type,
        {{ clean_city('city') }} as city,
        {{ clean_text('street_address') }} as street_address,
        {{ to_double('latitude') }} as latitude,
        {{ to_double('longitude') }} as longitude,
        {{ to_int('avg_prep_time_mins') }} as avg_prep_time_mins,
        {{ to_bool('is_active') }} as is_active,
        {{ to_timestamp_utc('created_at') }} as created_at,
        {{ to_timestamp_utc('updated_at') }} as updated_at,
        {{ raw_metadata() }}
    from source
)

select * from cleaned
where restaurant_id is not null
{{ dedupe('restaurant_id', 'updated_at desc nulls last, _ingested_at desc') }}
