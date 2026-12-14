with orders as (
    select
        restaurant_id,
        count(*) as orders,
        sum(case when is_delivered then 1 else 0 end) as delivered_orders,
        sum(case when is_cancelled then 1 else 0 end) * 1.0 / nullif(count(*), 0) as cancellation_rate,
        avg(case when is_delivered then mins_preparing end) as avg_mins_preparing,
        avg(case when is_delivered then mins_preparing - restaurant_expected_prep_mins end) as avg_prep_overrun_mins,
        sum(case when delay_driver = 'restaurant_prep' then 1 else 0 end) * 1.0
        / nullif(sum(case when is_delivered then 1 else 0 end), 0) as share_delayed_by_kitchen,
        sum(case when is_delivered then subtotal_amount else 0 end) as gross_merchandise_value,
        sum(commission_revenue) as commission_revenue,
        sum(net_contribution) as net_contribution,
        sum(support_tickets) as support_tickets,
        sum(refund_amount) as refund_amount
    from {{ ref('fct_orders') }}
    group by restaurant_id
)

select
    r.restaurant_id,
    r.restaurant_name,
    r.cuisine_type,
    r.city,
    r.is_active,
    r.current_commission_pct,
    r.avg_prep_time_mins as listed_prep_time_mins,
    coalesce(o.orders, 0) as orders,
    coalesce(o.delivered_orders, 0) as delivered_orders,
    o.cancellation_rate,
    o.avg_mins_preparing,
    o.avg_prep_overrun_mins,
    o.share_delayed_by_kitchen,
    coalesce(o.gross_merchandise_value, 0) as gross_merchandise_value,
    coalesce(o.commission_revenue, 0) as commission_revenue,
    r.onboarding_fees_total,
    coalesce(o.net_contribution, 0) as net_contribution,
    coalesce(o.support_tickets, 0) as support_tickets,
    coalesce(o.refund_amount, 0) as refund_amount,
    coalesce(o.refund_amount, 0) / nullif(o.gross_merchandise_value, 0) as refund_rate
from {{ ref('dim_restaurants') }} as r
left join orders as o on r.restaurant_id = o.restaurant_id
