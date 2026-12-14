{#- Daily unit economics by city and cuisine: where does CDEBite make or lose money per order? -#}
select
    order_date,
    city,
    cuisine_type,
    count(*) as orders,
    sum(case when is_delivered then 1 else 0 end) as delivered_orders,
    sum(case when is_cancelled then 1 else 0 end) as cancelled_orders,
    sum(case when is_delivered then subtotal_amount else 0 end) as gross_merchandise_value,
    sum(commission_revenue) as commission_revenue,
    sum(delivery_fee_revenue) as delivery_fee_revenue,
    sum(platform_revenue) as platform_revenue,
    sum(promo_cost) as promo_cost,
    sum(refund_amount) as refund_cost,
    sum(courier_cost) as courier_cost,
    sum(net_contribution) as net_contribution,
    sum(net_contribution) / nullif(sum(case when is_delivered then 1 else 0 end), 0) as net_contribution_per_delivered_order,
    sum(case when net_contribution < 0 then 1 else 0 end) as loss_making_orders,
    sum(failed_payment_attempts) as failed_payment_attempts
from {{ ref('fct_orders') }}
group by order_date, city, cuisine_type
