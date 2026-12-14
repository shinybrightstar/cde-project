with source as (
    select * from {{ source('supabase', 'users') }}
),

cleaned as (
    select
        {{ clean_id('user_id') }} as user_id,
        {{ clean_text('full_name') }} as full_name,
        {{ clean_lower('email') }} as email,
        nullif({{ regex_replace_all('phone_number', '[^0-9+]', '') }}, '') as phone_number,
        {{ clean_city('city') }} as city,
        {{ to_timestamp_utc('signup_at') }} as signup_at,
        {{ clean_lower('account_status') }} as account_status,
        {{ to_timestamp_utc('updated_at') }} as updated_at,
        {{ raw_metadata() }}
    from source
)

select
    *,
    coalesce({{ regex_match('email', '^[^@[:space:]]+@[^@[:space:]]+[.][a-z]{2,}$') }}, false) as is_valid_email
from cleaned
where user_id is not null
{{ dedupe('user_id', 'updated_at desc nulls last, _ingested_at desc') }}
