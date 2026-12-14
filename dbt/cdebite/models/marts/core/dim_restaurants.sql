with restaurants as (
    select * from {{ ref('stg_supabase__restaurants') }}
),

current_contract as (
    select *
    from {{ ref('stg_gsheets__restaurant_contracts') }}
    {{ dedupe('restaurant_id', 'effective_from desc') }}
),

onboarding as (
    select
        restaurant_id,
        sum(onboarding_fee) as onboarding_fees_total
    from {{ ref('stg_gsheets__restaurant_contracts') }}
    group by restaurant_id
)

select
    r.restaurant_id,
    r.restaurant_name,
    r.cuisine_type,
    r.city,
    r.street_address,
    r.latitude,
    r.longitude,
    r.avg_prep_time_mins,
    r.is_active,
    r.created_at,
    c.contract_id as current_contract_id,
    c.commission_pct as current_commission_pct,
    c.effective_from as current_contract_from,
    coalesce(ob.onboarding_fees_total, 0) as onboarding_fees_total
from restaurants as r
left join current_contract as c on r.restaurant_id = c.restaurant_id
left join onboarding as ob on r.restaurant_id = ob.restaurant_id
