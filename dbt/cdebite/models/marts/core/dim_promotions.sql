select
    campaign_id,
    campaign_name,
    promo_code,
    discount_type,
    discount_value,
    min_order_subtotal,
    start_date,
    end_date,
    target_city,
    is_all_cities
from {{ ref('stg_gsheets__marketing_campaigns') }}
