-- net_contribution must equal its components, so every report built on it reconciles.
select order_id
from {{ ref('fct_orders') }}
where abs(net_contribution - (platform_revenue - promo_cost - refund_amount - courier_cost)) > 0.01
