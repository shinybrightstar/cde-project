{#- Why are deliveries late? Split of each stage by city, cuisine and local hour of day. -#}
select
    order_date,
    city,
    cuisine_type,
    placed_hour_local,
    is_peak_order,
    count(*) as orders,
    sum(case when is_delivered then 1 else 0 end) as delivered_orders,
    sum(case when is_cancelled then 1 else 0 end) as cancelled_orders,
    avg(case when is_delivered then mins_to_accept end) as avg_mins_to_accept,
    avg(case when is_delivered then mins_preparing end) as avg_mins_preparing,
    avg(case when is_delivered then mins_preparing - restaurant_expected_prep_mins end) as avg_prep_overrun_mins,
    avg(case when is_delivered then mins_in_transit end) as avg_mins_in_transit,
    avg(case when is_delivered then mins_total_delivery end) as avg_mins_total_delivery,
    sum(case when is_late then 1 else 0 end) as late_orders,
    sum(case when is_late then 1 else 0 end) * 1.0 / nullif(sum(case when is_delivered then 1 else 0 end), 0) as late_rate,
    sum(case when delay_driver = 'restaurant_prep' then 1 else 0 end) as delayed_by_restaurant,
    sum(case when delay_driver = 'courier_transit' then 1 else 0 end) as delayed_in_transit,
    sum(case when delay_driver = 'order_acceptance' then 1 else 0 end) as delayed_at_acceptance,
    sum(case when is_off_shift_delivery then 1 else 0 end) as off_shift_deliveries
from {{ ref('fct_orders') }}
group by order_date, city, cuisine_type, placed_hour_local, is_peak_order
