{#- Grain: one row per (de-duplicated) payment attempt. -#}
select
    payment_id,
    order_id,
    attempt_number,
    payment_method,
    payment_status,
    payment_status_raw,
    amount,
    currency,
    provider_txn_ref,
    created_at,
    cast(created_at as date) as payment_date,
    attempt_number > 1 as is_retry
from {{ ref('stg_supabase__payments') }}
