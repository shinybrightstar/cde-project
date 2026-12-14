select
    i.order_item_id,
    i.order_id,
    o.restaurant_id,
    o.order_date,
    i.item_name,
    i.item_category,
    i.quantity,
    i.unit_price,
    i.line_total,
    i.is_line_total_derived
from {{ ref('stg_supabase__order_items') }} as i
left join {{ ref('fct_orders') }} as o on i.order_id = o.order_id
