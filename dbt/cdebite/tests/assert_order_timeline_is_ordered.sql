-- A delivered order's milestones must happen in order: placed <= preparing <= picked up <= delivered.
select
    order_id,
    placed_at,
    preparing_at,
    picked_up_at,
    delivered_at
from {{ ref('fct_orders') }}
where
    is_delivered
    and (preparing_at < placed_at or picked_up_at < preparing_at or delivered_at < picked_up_at)
