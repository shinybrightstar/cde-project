{#- One row per order: the latest version (orders are updated as they move through statuses). -#}
with source as (
    select * from {{ source('supabase', 'orders') }}
),

cleaned as (
    select
        {{ clean_id('order_id') }} as order_id,
        {{ clean_id('user_id') }} as user_id,
        {{ clean_id('restaurant_id') }} as restaurant_id,
        {{ clean_id('courier_id') }} as courier_id,
        {{ clean_upper('promo_code') }} as promo_code,
        {{ clean_lower('order_status') }} as order_status,
        {{ to_number('subtotal_amount') }} as subtotal_amount,
        coalesce({{ to_number('delivery_fee') }}, 0) as delivery_fee,
        coalesce({{ to_number('discount_amount') }}, 0) as discount_amount,
        {{ to_number('total_amount') }} as total_amount,
        {{ to_timestamp_utc('placed_at') }} as placed_at,
        {{ to_timestamp_utc('preparing_at') }} as preparing_at,
        {{ to_timestamp_utc('picked_up_at') }} as picked_up_at,
        {{ to_timestamp_utc('delivered_at') }} as delivered_at,
        {{ to_timestamp_utc('cancelled_at') }} as cancelled_at,
        {{ to_timestamp_utc('updated_at') }} as updated_at,
        {{ raw_metadata() }}
    from source
)

select * from cleaned
where order_id is not null
{{ dedupe('order_id', 'updated_at desc nulls last, _ingested_at desc') }}
