{#- order_id in the sheet is often typed as '#UPPER-CASE-UUID'; clean_id normalises it to match Supabase. -#}
with source as (
    select * from {{ source('gsheets', 'support_refunds_disputes') }}
    where {{ latest_snapshot_only(source('gsheets', 'support_refunds_disputes')) }}
)

select
    {{ clean_upper('ticket_id') }} as ticket_id,
    {{ clean_id('order_id') }} as order_id,
    {{ clean_text('order_id') }} as order_id_raw,
    {{ clean_lower('reason') }} as reason,
    {{ to_number('refund_amount') }} as refund_amount,
    {{ clean_lower('status') }} as ticket_status,
    {{ to_timestamp_utc('created_at') }} as created_at,
    {{ raw_metadata() }}
from source
where {{ clean_text('ticket_id') }} is not null
{{ dedupe(clean_upper('ticket_id'), '_ingested_at desc') }}
