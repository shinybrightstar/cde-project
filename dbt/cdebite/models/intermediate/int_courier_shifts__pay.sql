{#-
  Courier pay per shift = hours x base hourly rate + peak bonus for each peak-hour order.
  The base pay is then spread evenly over the shift's orders to cost each delivery.
-#}
with shifts as (
    select * from {{ ref('stg_gsheets__courier_shifts') }}
),

assigned as (
    select * from {{ ref('int_orders__shift_assignment') }}
    where shift_id is not null
),

per_shift as (
    select
        shift_id,
        count(*) as orders_handled,
        sum(case when is_peak_hour then 1 else 0 end) as peak_orders
    from assigned
    group by shift_id
)

select
    s.shift_id,
    s.courier_id,
    s.city,
    s.vehicle_type,
    s.shift_start_at,
    s.shift_end_at,
    cast(s.shift_start_at as date) as shift_date,
    s.shift_hours,
    s.base_hourly_rate,
    s.peak_bonus_per_order,
    coalesce(p.orders_handled, 0) as orders_handled,
    coalesce(p.peak_orders, 0) as peak_orders,
    s.shift_hours * s.base_hourly_rate as base_pay,
    coalesce(p.peak_orders, 0) * s.peak_bonus_per_order as peak_bonus_pay,
    s.shift_hours * s.base_hourly_rate + coalesce(p.peak_orders, 0) * s.peak_bonus_per_order as total_pay,
    coalesce(p.orders_handled, 0) / nullif(s.shift_hours, 0) as orders_per_hour,
    coalesce(p.orders_handled, 0) = 0 as is_idle_shift
from shifts as s
left join per_shift as p on s.shift_id = p.shift_id
