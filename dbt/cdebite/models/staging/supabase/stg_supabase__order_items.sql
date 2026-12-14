with source as (
    select * from {{ source('supabase', 'order_items') }}
),

cleaned as (
    select
        {{ clean_id('order_item_id') }} as order_item_id,
        {{ clean_id('order_id') }} as order_id,
        {{ clean_text('item_name') }} as item_name,
        {{ clean_lower('item_category') }} as item_category,
        {{ to_int('quantity') }} as quantity,
        {{ to_number('unit_price') }} as unit_price,
        {{ to_number('line_total') }} as line_total_reported,
        {{ to_timestamp_utc('created_at') }} as created_at,
        {{ raw_metadata() }}
    from source
)

select
    *,
    -- Missing line totals are rebuilt from quantity x unit price.
    coalesce(line_total_reported, quantity * unit_price) as line_total,
    line_total_reported is null as is_line_total_derived
from cleaned
where order_item_id is not null
{{ dedupe('order_item_id', '_ingested_at desc') }}
