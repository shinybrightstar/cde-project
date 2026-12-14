{#- Collapses payment attempts (including retries) to one row per order. -#}
with payments as (
    select * from {{ ref('stg_supabase__payments') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by order_id, payment_status = 'succeeded'
            order by attempt_number desc, created_at desc
        ) as rn
    from payments
)

select
    order_id,
    count(*) as payment_attempts,
    sum(case when payment_status = 'failed' then 1 else 0 end) as failed_attempts,
    max(case when payment_status = 'succeeded' then 1 else 0 end) = 1 as is_paid,
    max(case when payment_status = 'refunded' then 1 else 0 end) = 1 as is_payment_refunded,
    sum(case when payment_status = 'succeeded' then amount else 0 end) as amount_captured,
    sum(case when payment_status = 'refunded' then amount else 0 end) as amount_refunded_via_gateway,
    max(case when payment_status = 'succeeded' and rn = 1 then payment_method end) as payment_method,
    min(created_at) as first_attempt_at,
    max(case when payment_status = 'succeeded' then created_at end) as paid_at
from ranked
group by order_id
