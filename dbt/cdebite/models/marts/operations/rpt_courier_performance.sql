with shifts as (
    select
        courier_id,
        count(*) as shifts,
        sum(shift_hours) as hours_scheduled,
        sum(case when is_idle_shift then 1 else 0 end) as idle_shifts,
        sum(total_pay) as total_pay,
        sum(peak_bonus_pay) as peak_bonus_pay
    from {{ ref('fct_courier_shifts') }}
    group by courier_id
),

deliveries as (
    select
        courier_id,
        count(*) as deliveries,
        avg(mins_in_transit) as avg_mins_in_transit,
        sum(case when is_late then 1 else 0 end) * 1.0 / nullif(count(*), 0) as late_rate,
        sum(case when has_late_delivery_complaint then 1 else 0 end) as late_complaints
    from {{ ref('fct_orders') }}
    where is_delivered
    group by courier_id
),

gps as (
    select
        courier_id,
        sum(distance_km) as distance_km,
        avg(avg_speed_kmh) as avg_speed_kmh
    from {{ ref('fct_deliveries_gps') }}
    group by courier_id
)

select
    c.courier_id,
    c.full_name,
    c.city,
    c.vehicle_type,
    coalesce(s.shifts, 0) as shifts,
    coalesce(s.hours_scheduled, 0) as hours_scheduled,
    coalesce(s.idle_shifts, 0) as idle_shifts,
    coalesce(d.deliveries, 0) as deliveries,
    coalesce(d.deliveries, 0) / nullif(s.hours_scheduled, 0) as deliveries_per_hour,
    d.avg_mins_in_transit,
    d.late_rate,
    coalesce(d.late_complaints, 0) as late_complaints,
    coalesce(s.total_pay, 0) as total_pay,
    coalesce(s.peak_bonus_pay, 0) as peak_bonus_pay,
    s.total_pay / nullif(d.deliveries, 0) as cost_per_delivery,
    g.distance_km,
    g.avg_speed_kmh
from {{ ref('dim_couriers') }} as c
left join shifts as s on c.courier_id = s.courier_id
left join deliveries as d on c.courier_id = d.courier_id
left join gps as g on c.courier_id = g.courier_id
