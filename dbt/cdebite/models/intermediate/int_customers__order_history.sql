{#- Per customer order sequence, used for first/repeat order and promo retention analysis. -#}
with orders as (
    select
        order_id,
        user_id,
        placed_at,
        promo_code
    from {{ ref('stg_supabase__orders') }}
    where order_status = 'delivered'
)

select
    order_id,
    user_id,
    placed_at,
    promo_code,
    row_number() over (partition by user_id order by placed_at, order_id) as customer_order_number,
    lead(placed_at) over (partition by user_id order by placed_at, order_id) as next_order_at
from orders
