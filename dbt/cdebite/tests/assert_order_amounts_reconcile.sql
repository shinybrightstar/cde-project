-- total_amount should equal subtotal + delivery fee - discount (within 1 cent).
{{ config(severity='warn') }}
select
    order_id,
    subtotal_amount,
    delivery_fee,
    discount_amount,
    total_amount
from {{ ref('fct_orders') }}
where has_amount_mismatch
