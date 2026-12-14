{#- Commission terms change over time: each row is valid from effective_from to effective_to (inclusive). -#}
with source as (
    select * from {{ source('gsheets', 'restaurant_commission_contracts') }}
    where {{ latest_snapshot_only(source('gsheets', 'restaurant_commission_contracts')) }}
)

select
    {{ clean_upper('contract_id') }} as contract_id,
    {{ clean_id('restaurant_id') }} as restaurant_id,
    {{ clean_text('restaurant_name') }} as restaurant_name,
    {{ to_number('commission_pct', 4) }} as commission_pct,
    {{ to_number('commission_pct', 4) }} / 100 as commission_rate,
    coalesce({{ to_number('onboarding_fee') }}, 0) as onboarding_fee,
    {{ to_date_clean('effective_from') }} as effective_from,
    {{ to_date_clean('effective_to') }} as effective_to,
    {{ to_date_clean('effective_to') }} >= cast('2099-01-01' as date) as is_open_ended,
    {{ raw_metadata() }}
from source
where {{ clean_text('contract_id') }} is not null
{{ dedupe(clean_upper('contract_id'), '_ingested_at desc') }}
