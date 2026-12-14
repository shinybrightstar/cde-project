{#-
  The central order model: one row per order with timings, commercial terms in force
  at order time, payments, refunds and courier cost, and the resulting contribution margin.

  Margin assumptions (see docs/HANDOVER.md):
  * platform revenue = restaurant commission on the subtotal + delivery fee
  * promotional discounts are funded by CDEBite
  * approved support refunds are a CDEBite cost
  * courier cost = the shift's base pay spread over its orders + the peak bonus if picked up at peak
-#}
with orders as (
    select * from {{ ref('stg_supabase__orders') }}
),

restaurants as (
    select * from {{ ref('stg_supabase__restaurants') }}
),

contracts as (
    select * from {{ ref('stg_gsheets__restaurant_contracts') }}
),

campaigns as (
    select * from {{ ref('stg_gsheets__marketing_campaigns') }}
),

payments as (
    select * from {{ ref('int_payments__order_summary') }}
),

refunds as (
    select
        order_id,
        count(*) as support_tickets,
        sum(case when ticket_status = 'approved' then refund_amount else 0 end) as approved_refund_amount,
        sum(case when ticket_status = 'pending' then refund_amount else 0 end) as pending_refund_amount,
        max(case when reason = 'late_delivery' then 1 else 0 end) = 1 as has_late_delivery_complaint
    from {{ ref('stg_gsheets__support_tickets') }}
    group by order_id
),

shift_assignment as (
    select * from {{ ref('int_orders__shift_assignment') }}
),

shift_pay as (
    select
        shift_id,
        base_pay,
        orders_handled
    from {{ ref('int_courier_shifts__pay') }}
),

joined as (
    select
        o.order_id,
        o.user_id,
        o.restaurant_id,
        o.courier_id,
        o.promo_code,
        c.campaign_id,
        o.order_status,
        o.order_status = 'delivered' as is_delivered,
        o.order_status = 'cancelled' as is_cancelled,
        r.city,
        r.cuisine_type,
        o.placed_at,
        o.preparing_at,
        o.picked_up_at,
        o.delivered_at,
        o.cancelled_at,
        cast(o.placed_at as date) as order_date,
        {{ to_lisbon_time('o.placed_at') }} as placed_at_local,

        -- timings (minutes)
        {{ dbt.datediff('o.placed_at', 'o.preparing_at', 'second') }} / 60.0 as mins_to_accept,
        {{ dbt.datediff('o.preparing_at', 'o.picked_up_at', 'second') }} / 60.0 as mins_preparing,
        {{ dbt.datediff('o.picked_up_at', 'o.delivered_at', 'second') }} / 60.0 as mins_in_transit,
        {{ dbt.datediff('o.placed_at', 'o.delivered_at', 'second') }} / 60.0 as mins_total_delivery,
        r.avg_prep_time_mins as restaurant_expected_prep_mins,

        -- amounts
        o.subtotal_amount,
        o.delivery_fee,
        o.discount_amount,
        o.total_amount,
        abs(o.subtotal_amount + o.delivery_fee - o.discount_amount - o.total_amount) > 0.01 as has_amount_mismatch,
        ct.contract_id,
        coalesce(ct.commission_rate, 0) as commission_rate,
        ct.contract_id is null as is_missing_contract,

        -- payments and refunds
        coalesce(p.payment_attempts, 0) as payment_attempts,
        coalesce(p.failed_attempts, 0) as failed_payment_attempts,
        coalesce(p.is_paid, false) as is_paid,
        p.payment_method,
        coalesce(p.amount_captured, 0) as amount_captured,
        coalesce(rf.support_tickets, 0) as support_tickets,
        coalesce(rf.approved_refund_amount, 0) as refund_amount,
        coalesce(rf.pending_refund_amount, 0) as pending_refund_amount,
        coalesce(rf.has_late_delivery_complaint, false) as has_late_delivery_complaint,

        -- courier
        sa.shift_id,
        coalesce(sa.is_peak_hour, false) as is_peak_pickup,
        case
            when sa.shift_id is not null
                then
                    sp.base_pay / nullif(sp.orders_handled, 0)
                    + case when sa.is_peak_hour then sa.peak_bonus_per_order else 0 end
            else 0
        end as courier_cost,
        o.courier_id is not null and o.picked_up_at is not null and sa.shift_id is null as is_off_shift_delivery
    from orders as o
    left join restaurants as r on o.restaurant_id = r.restaurant_id
    left join contracts as ct
        on
            o.restaurant_id = ct.restaurant_id
            and cast(o.placed_at as date) between ct.effective_from and ct.effective_to
    left join campaigns as c
        on
            o.promo_code = c.promo_code
            and cast(o.placed_at as date) between c.start_date and c.end_date
    left join payments as p on o.order_id = p.order_id
    left join refunds as rf on o.order_id = rf.order_id
    left join shift_assignment as sa on o.order_id = sa.order_id
    left join shift_pay as sp on sa.shift_id = sp.shift_id
)

select
    *,
    extract(hour from placed_at_local) as placed_hour_local,
    extract(hour from placed_at_local) in ({{ var('peak_hours') | join(', ') }}) as is_peak_order,
    mins_total_delivery > {{ var('late_delivery_threshold_mins') }} as is_late,
    case
        when not is_delivered then null
        when mins_preparing - restaurant_expected_prep_mins > 10 then 'restaurant_prep'
        when mins_in_transit > 30 then 'courier_transit'
        when mins_to_accept > 5 then 'order_acceptance'
        else 'on_track'
    end as delay_driver,
    -- margin components (zero revenue on cancelled orders)
    case when is_delivered then subtotal_amount * commission_rate else 0 end as commission_revenue,
    case when is_delivered then delivery_fee else 0 end as delivery_fee_revenue,
    case when is_delivered then discount_amount else 0 end as promo_cost,
    case when is_delivered then subtotal_amount * commission_rate + delivery_fee else 0 end as platform_revenue,
    case when is_delivered then subtotal_amount * commission_rate + delivery_fee - discount_amount else 0 end
    - refund_amount - courier_cost as net_contribution
from joined
