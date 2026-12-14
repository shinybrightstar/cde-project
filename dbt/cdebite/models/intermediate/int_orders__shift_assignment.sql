{#- Matches each delivered order to the courier shift that covers its pickup time. -#}
with orders as (
    select
        order_id,
        courier_id,
        picked_up_at,
        delivered_at
    from {{ ref('stg_supabase__orders') }}
    where courier_id is not null and picked_up_at is not null
),

shifts as (
    select * from {{ ref('stg_gsheets__courier_shifts') }}
)

select
    o.order_id,
    o.courier_id,
    s.shift_id,
    s.base_hourly_rate,
    s.peak_bonus_per_order,
    extract(hour from {{ to_lisbon_time('o.picked_up_at') }}) in ({{ var('peak_hours') | join(', ') }}) as is_peak_hour
from orders as o
left join shifts as s
    on
        o.courier_id = s.courier_id
        and o.picked_up_at >= s.shift_start_at
        and o.picked_up_at < s.shift_end_at
{{ dedupe('o.order_id', 's.shift_start_at') }}
