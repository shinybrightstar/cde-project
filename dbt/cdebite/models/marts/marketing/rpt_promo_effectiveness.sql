{#-
  Does a promo code bring customers back, or only buy one discounted order?
  A promo order is "retained" if the same customer orders again within the repeat window.
-#}
with history as (
    select * from {{ ref('int_customers__order_history') }}
),

orders as (
    select * from {{ ref('fct_orders') }} where is_delivered
),

promo_orders as (
    select
        coalesce(o.promo_code, 'NO_PROMO') as promo_code,
        o.campaign_id,
        o.order_id,
        o.user_id,
        o.discount_amount,
        o.net_contribution,
        o.subtotal_amount,
        h.customer_order_number = 1 as is_first_order,
        h.next_order_at is not null
        and {{ dbt.datediff('h.placed_at', 'h.next_order_at', 'day') }} <= {{ var('repeat_window_days') }} as reordered_within_window
    from orders as o
    inner join history as h on o.order_id = h.order_id
)

select
    p.promo_code,
    max(p.campaign_id) as campaign_id,
    max(c.campaign_name) as campaign_name,
    max(c.discount_type) as discount_type,
    count(*) as orders,
    count(distinct p.user_id) as customers,
    sum(case when p.is_first_order then 1 else 0 end) as first_orders,
    sum(case when p.is_first_order then 1 else 0 end) * 1.0 / count(*) as share_first_orders,
    sum(case when p.reordered_within_window then 1 else 0 end) * 1.0 / count(*) as repeat_rate,
    sum(p.discount_amount) as discount_cost,
    avg(p.subtotal_amount) as avg_basket,
    sum(p.net_contribution) as net_contribution,
    sum(p.net_contribution) / count(*) as net_contribution_per_order,
    sum(p.discount_amount) / nullif(sum(case when p.reordered_within_window then 1 else 0 end), 0) as discount_cost_per_retained_order
from promo_orders as p
left join {{ ref('dim_promotions') }} as c on p.promo_code = c.promo_code
group by p.promo_code
