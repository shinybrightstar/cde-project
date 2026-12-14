{#- Summarises the GPS trail of each delivery: distance travelled, speed and telemetry quality. -#}
with pings as (
    select * from {{ ref('stg_s3_events__driver_gps_pings') }}
    where order_id is not null and is_valid_position
),

ordered as (
    select
        *,
        lag(latitude) over (partition by order_id order by pinged_at) as prev_lat,
        lag(longitude) over (partition by order_id order by pinged_at) as prev_lon
    from pings
)

select
    order_id,
    max(courier_id) as courier_id,
    count(*) as ping_count,
    min(pinged_at) as first_ping_at,
    max(pinged_at) as last_ping_at,
    coalesce(sum(case when prev_lat is not null then {{ haversine_km('prev_lat', 'prev_lon', 'latitude', 'longitude') }} end), 0) as distance_km,
    avg(speed_kmh) as avg_speed_kmh,
    avg(accuracy_m) as avg_accuracy_m,
    avg(receive_lag_seconds) as avg_receive_lag_seconds,
    min(battery_pct) as min_battery_pct
from ordered
group by order_id
