select
    courier_id,
    full_name,
    phone_number,
    city,
    vehicle_type,
    created_at
from {{ ref('stg_supabase__couriers') }}
