{#-
  One row per payment attempt. Two kinds of duplicates are removed:
  * the same payment_id landed more than once (re-extraction overlap);
  * a gateway retry recorded twice under different payment_ids with the same provider_txn_ref.
-#}
with source as (
    select * from {{ source('supabase', 'payments') }}
),

cleaned as (
    select
        {{ clean_id('payment_id') }} as payment_id,
        {{ clean_id('order_id') }} as order_id,
        {{ clean_lower('payment_method') }} as payment_method,
        case
            when {{ clean_lower('payment_status') }} in ('succeeded', 'success', 'paid', 'completed', 'captured') then 'succeeded'
            when {{ clean_lower('payment_status') }} in ('failed', 'declined', 'error', 'rejected') then 'failed'
            when {{ clean_lower('payment_status') }} in ('refunded', 'refund') then 'refunded'
            else {{ clean_lower('payment_status') }}
        end as payment_status,
        {{ clean_lower('payment_status') }} as payment_status_raw,
        {{ to_number('amount') }} as amount,
        {{ clean_upper('currency') }} as currency,
        {{ clean_text('provider_txn_ref') }} as provider_txn_ref,
        {{ to_int('attempt_number') }} as attempt_number,
        {{ to_timestamp_utc('created_at') }} as created_at,
        {{ to_timestamp_utc('updated_at') }} as updated_at,
        {{ raw_metadata() }}
    from source
),

unique_payment_ids as (
    select * from cleaned
    where payment_id is not null
    {{ dedupe('payment_id', 'updated_at desc nulls last, _ingested_at desc') }}
)

select * from unique_payment_ids
{{ dedupe("order_id, coalesce(provider_txn_ref, payment_id)", 'updated_at desc nulls last, payment_id') }}
