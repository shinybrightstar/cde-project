{#-
  Cleaning and type-parsing macros.

  The raw layer stores every value as text, so staging models use these macros to
  turn messy text into typed columns. Each macro has a DuckDB (local/CI) variant
  and a Snowflake (prod) variant, chosen through adapter.dispatch. Every parser is
  "try" based: an unparseable value becomes NULL instead of failing the run, and
  dbt tests then report NULL rates on columns that must be populated.
-#}

{# ---------------------------------------------------------------- text #}

{% macro clean_text(col) -%}
    nullif(trim({{ col }}), '')
{%- endmacro %}

{% macro clean_lower(col) -%}
    lower(nullif(trim({{ col }}), ''))
{%- endmacro %}

{% macro clean_upper(col) -%}
    upper(nullif(trim({{ col }}), ''))
{%- endmacro %}

{#- 'lisbon ', 'LISBON', 'Lisboa' -> 'Lisbon' -#}
{% macro clean_city(col) -%}
    case lower(nullif(trim({{ col }}), ''))
        when 'lisboa' then 'Lisbon'
        when 'oporto' then 'Porto'
        else {{ initcap_portable("lower(nullif(trim(" ~ col ~ "), ''))") }}
    end
{%- endmacro %}

{% macro initcap_portable(expr) -%}
    {{ return(adapter.dispatch('initcap_portable', 'cdebite')(expr)) }}
{%- endmacro %}
{% macro default__initcap_portable(expr) -%}
    upper(substr({{ expr }}, 1, 1)) || substr({{ expr }}, 2)
{%- endmacro %}
{% macro snowflake__initcap_portable(expr) -%}
    initcap({{ expr }})
{%- endmacro %}

{#- '#C2C37A5D-6960-...' -> 'c2c37a5d-6960-...' : IDs are compared lower-case, without stray symbols -#}
{% macro clean_id(col) -%}
    lower(nullif(regexp_replace(trim({{ col }}), '^[#[:space:]]+', ''), ''))
{%- endmacro %}

{# ---------------------------------------------------------------- numbers / booleans #}

{% macro to_number(col, scale=2) -%}
    {{ return(adapter.dispatch('to_number', 'cdebite')(col, scale)) }}
{%- endmacro %}
{% macro default__to_number(col, scale) -%}
    try_cast(replace(regexp_replace(nullif(trim({{ col }}), ''), '[€$[:space:]]', '', 'g'), ',', '.') as decimal(18, {{ scale }}))
{%- endmacro %}
{% macro snowflake__to_number(col, scale) -%}
    try_to_decimal(replace(regexp_replace(nullif(trim({{ col }}), ''), '[€$[:space:]]', ''), ',', '.'), 18, {{ scale }})
{%- endmacro %}

{% macro to_double(col) -%}
    {{ return(adapter.dispatch('to_double', 'cdebite')(col)) }}
{%- endmacro %}
{% macro default__to_double(col) -%}
    try_cast(nullif(trim({{ col }}), '') as double)
{%- endmacro %}
{% macro snowflake__to_double(col) -%}
    try_to_double(nullif(trim({{ col }}), ''))
{%- endmacro %}

{% macro to_int(col) -%}
    {{ return(adapter.dispatch('to_int', 'cdebite')(col)) }}
{%- endmacro %}
{% macro default__to_int(col) -%}
    try_cast(try_cast(nullif(trim({{ col }}), '') as double) as integer)
{%- endmacro %}
{% macro snowflake__to_int(col) -%}
    try_to_number(nullif(trim({{ col }}), ''))::integer
{%- endmacro %}

{% macro to_bool(col) -%}
    case
        when lower(trim({{ col }})) in ('true', 't', '1', 'yes', 'y') then true
        when lower(trim({{ col }})) in ('false', 'f', '0', 'no', 'n') then false
    end
{%- endmacro %}

{# ---------------------------------------------------------------- timestamps #}

{#-
  Parses the formats seen in CDEBite sources into a timezone-less UTC timestamp:
    2026-10-01 11:00:00 | 2026-10-01 3:00:00 (single-digit hour) | 2026-10-01 4:36
    2026-10-01T11:00:00Z | ...+01:00 (converted to UTC) | 01/10/2026 11:05 (day first, Portugal)
    1759316400 (epoch seconds) | 1759316400000 (epoch milliseconds)
  Values without a zone are assumed to already be UTC.
-#}
{% macro to_timestamp_utc(col) -%}
    {{ return(adapter.dispatch('to_timestamp_utc', 'cdebite')(col)) }}
{%- endmacro %}

{% macro default__to_timestamp_utc(col) -%}
    {%- set s = "nullif(trim(" ~ col ~ "), '')" -%}
    case
        when regexp_matches({{ s }}, '^[0-9]{13}$') then to_timestamp(cast({{ s }} as bigint) / 1000.0)::timestamp
        when regexp_matches({{ s }}, '^[0-9]{10}$') then to_timestamp(cast({{ s }} as bigint))::timestamp
        when regexp_matches({{ s }}, '(Z|[+-][0-9]{2}:?[0-9]{2})$')
            then cast(timezone('UTC', try_cast({{ s }} as timestamptz)) as timestamp)
        else coalesce(
            try_cast({{ s }} as timestamp),
            try_strptime({{ s }}, '%d/%m/%Y %H:%M:%S'),
            try_strptime({{ s }}, '%d/%m/%Y %H:%M'),
            try_strptime({{ s }}, '%d/%m/%Y'),
            try_strptime({{ s }}, '%Y-%m-%d %H:%M')
        )
    end
{%- endmacro %}

{% macro snowflake__to_timestamp_utc(col) -%}
    {#- Zero-pad a single-digit hour ("2026-10-01 3:00:00") before parsing. -#}
    {%- set s = "regexp_replace(nullif(trim(" ~ col ~ "), ''), ' ([0-9]):', ' 0\\\\1:')" -%}
    case
        when regexp_like({{ s }}, '^[0-9]{13}$') then to_timestamp_ntz(try_to_number({{ s }}), 3)
        when regexp_like({{ s }}, '^[0-9]{10}$') then to_timestamp_ntz(try_to_number({{ s }}), 0)
        when regexp_like({{ s }}, '.*(Z|[+-][0-9]{2}:?[0-9]{2})$')
            then convert_timezone('UTC', try_to_timestamp_tz({{ s }}))::timestamp_ntz
        else coalesce(
            try_to_timestamp_ntz({{ s }}, 'YYYY-MM-DD HH24:MI:SS.FF'),
            try_to_timestamp_ntz({{ s }}, 'YYYY-MM-DD HH24:MI:SS'),
            try_to_timestamp_ntz({{ s }}, 'YYYY-MM-DD"T"HH24:MI:SS'),
            try_to_timestamp_ntz({{ s }}, 'YYYY-MM-DD HH24:MI'),
            try_to_timestamp_ntz({{ s }}, 'DD/MM/YYYY HH24:MI:SS'),
            try_to_timestamp_ntz({{ s }}, 'DD/MM/YYYY HH24:MI'),
            try_to_timestamp_ntz({{ s }}, 'DD/MM/YYYY'),
            try_to_timestamp_ntz({{ s }}, 'YYYY-MM-DD')
        )
    end
{%- endmacro %}

{% macro to_date_clean(col) -%}
    cast({{ to_timestamp_utc(col) }} as date)
{%- endmacro %}

{#- UTC timestamp -> Lisbon wall-clock time (for hour-of-day and peak-hour analysis). -#}
{% macro to_lisbon_time(col) -%}
    {{ return(adapter.dispatch('to_lisbon_time', 'cdebite')(col)) }}
{%- endmacro %}
{% macro default__to_lisbon_time(col) -%}
    cast(timezone('Europe/Lisbon', timezone('UTC', {{ col }})) as timestamp)
{%- endmacro %}
{% macro snowflake__to_lisbon_time(col) -%}
    convert_timezone('UTC', 'Europe/Lisbon', {{ col }})
{%- endmacro %}

{# ---------------------------------------------------------------- JSON #}

{#- Read one key of a JSON string (event_properties) as text. -#}
{% macro json_text(col, key) -%}
    {{ return(adapter.dispatch('json_text', 'cdebite')(col, key)) }}
{%- endmacro %}
{% macro default__json_text(col, key) -%}
    json_extract_string(try_cast({{ col }} as json), '$.{{ key }}')
{%- endmacro %}
{% macro snowflake__json_text(col, key) -%}
    try_parse_json({{ col }}):{{ key }}::varchar
{%- endmacro %}

{# ---------------------------------------------------------------- dedup #}

{#-
  Keep one row per key: the latest version by `order_by` (e.g. updated_at desc,
  then the most recently ingested copy). QUALIFY works on DuckDB and Snowflake.
-#}
{% macro dedupe(partition_by, order_by) -%}
    qualify row_number() over (partition by {{ partition_by }} order by {{ order_by }}) = 1
{%- endmacro %}

{# ---------------------------------------------------------------- shared #}

{% macro regex_replace_all(col, pattern, replacement) -%}
    {{ return(adapter.dispatch('regex_replace_all', 'cdebite')(col, pattern, replacement)) }}
{%- endmacro %}
{% macro default__regex_replace_all(col, pattern, replacement) -%}
    regexp_replace({{ col }}, '{{ pattern }}', '{{ replacement }}', 'g')
{%- endmacro %}
{% macro snowflake__regex_replace_all(col, pattern, replacement) -%}
    regexp_replace({{ col }}, '{{ pattern }}', '{{ replacement }}')
{%- endmacro %}

{#- Ingestion metadata carried from the raw layer into every staging model. -#}
{% macro raw_metadata() -%}
    _batch_id,
    {{ to_timestamp_utc('_ingested_at') }} as _ingested_at,
    _source_object,
    _lake_file
{%- endmacro %}

{#- Sheets are re-snapshotted every run: keep only rows from the newest snapshot. -#}
{% macro latest_snapshot_only(relation) -%}
    _batch_id = (
        select max_by(_batch_id, _ingested_at) from {{ relation }}
    )
{%- endmacro %}

{#- Great-circle distance in km between two lat/lon points. -#}
{% macro haversine_km(lat1, lon1, lat2, lon2) -%}
    2 * 6371 * asin(sqrt(
        power(sin(radians({{ lat2 }} - {{ lat1 }}) / 2), 2)
        + cos(radians({{ lat1 }})) * cos(radians({{ lat2 }}))
        * power(sin(radians({{ lon2 }} - {{ lon1 }}) / 2), 2)
    ))
{%- endmacro %}

{#- Regex test (partial match). Avoid backslashes in patterns: Snowflake string literals eat them. -#}
{% macro regex_match(col, pattern) -%}
    {{ return(adapter.dispatch('regex_match', 'cdebite')(col, pattern)) }}
{%- endmacro %}
{% macro default__regex_match(col, pattern) -%}
    regexp_matches({{ col }}, '{{ pattern }}')
{%- endmacro %}
{% macro snowflake__regex_match(col, pattern) -%}
    regexp_instr({{ col }}, '{{ pattern }}') > 0
{%- endmacro %}
