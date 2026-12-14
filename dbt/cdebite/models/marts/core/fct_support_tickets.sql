select
    t.ticket_id,
    t.order_id,
    t.reason,
    t.refund_amount,
    t.ticket_status,
    t.created_at,
    o.order_id is not null as is_matched_to_order,
    o.restaurant_id,
    o.courier_id,
    o.city,
    o.is_late
from {{ ref('stg_gsheets__support_tickets') }} as t
left join {{ ref('fct_orders') }} as o on t.order_id = o.order_id
