with users as (
    select * from {{ ref('stg_supabase__users') }}
),

orders as (
    select * from {{ ref('int_orders__enriched') }}
),

stats as (
    select
        user_id,
        count(*) as total_orders,
        sum(case when is_delivered then 1 else 0 end) as delivered_orders,
        sum(case when is_cancelled then 1 else 0 end) as cancelled_orders,
        sum(case when is_delivered then total_amount else 0 end) as lifetime_spend,
        sum(case when promo_code is not null then 1 else 0 end) as promo_orders,
        min(placed_at) as first_order_at,
        max(placed_at) as last_order_at
    from orders
    group by user_id
)

select
    u.user_id,
    u.full_name,
    u.email,
    u.is_valid_email,
    u.phone_number,
    u.city,
    u.account_status,
    u.signup_at,
    coalesce(s.total_orders, 0) as total_orders,
    coalesce(s.delivered_orders, 0) as delivered_orders,
    coalesce(s.cancelled_orders, 0) as cancelled_orders,
    coalesce(s.lifetime_spend, 0) as lifetime_spend,
    coalesce(s.promo_orders, 0) as promo_orders,
    s.first_order_at,
    s.last_order_at,
    case
        when coalesce(s.delivered_orders, 0) = 0 then 'no_orders'
        when s.delivered_orders = 1 then 'one_time'
        when s.delivered_orders between 2 and 4 then 'occasional'
        else 'loyal'
    end as customer_segment,
    coalesce(s.promo_orders, 0) > 0 and s.promo_orders = s.total_orders as is_promo_only_customer
from users as u
left join stats as s on u.user_id = s.user_id
