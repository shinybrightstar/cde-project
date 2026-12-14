with source as (
    select * from {{ source('gsheets', 'marketing_campaigns_promos') }}
    where {{ latest_snapshot_only(source('gsheets', 'marketing_campaigns_promos')) }}
)

select
    {{ clean_upper('campaign_promo_id') }} as campaign_id,
    {{ clean_text('campaign_name') }} as campaign_name,
    {{ clean_upper('promo_code') }} as promo_code,
    {{ clean_lower('discount_type') }} as discount_type,
    {{ to_number('discount_value') }} as discount_value,
    {{ to_number('min_order_subtotal') }} as min_order_subtotal,
    {{ to_date_clean('start_date') }} as start_date,
    {{ to_date_clean('end_date') }} as end_date,
    case when {{ clean_upper('target_city') }} = 'ALL' then null else {{ clean_city('target_city') }} end as target_city,
    coalesce({{ clean_upper('target_city') }} = 'ALL', true) as is_all_cities,
    {{ raw_metadata() }}
from source
where {{ clean_text('campaign_promo_id') }} is not null
{{ dedupe(clean_upper('promo_code'), '_ingested_at desc') }}
