-- Approved refunds should never exceed what the customer paid.
{{ config(severity='warn') }}
select
    order_id,
    refund_amount,
    total_amount
from {{ ref('fct_orders') }}
where refund_amount > total_amount + 0.01
