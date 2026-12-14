{#- Grain: one row per delivered order with GPS telemetry. -#}
select
    g.*,
    o.mins_in_transit,
    g.distance_km / nullif(o.mins_in_transit / 60.0, 0) as effective_speed_kmh,
    o.city,
    o.is_late
from {{ ref('int_delivery__gps_tracks') }} as g
left join {{ ref('fct_orders') }} as o on g.order_id = o.order_id
