{#- Session funnel by day, platform and city: how many sessions reached each step (in order). -#}
{%- set steps = var('funnel_steps') -%}
with events as (
    select * from {{ ref('fct_app_events') }}
),

sessions as (
    select
        session_id,
        min(event_date) as session_date,
        max(device_platform) as device_platform,
        max(city) as city,
    {% for step in steps -%}
        max(case when event_name = '{{ step }}' then 1 else 0 end) as reached_{{ step }}{{ "," if not loop.last }}
    {% endfor %}
    from events
    group by session_id
)

select
    session_date,
    device_platform,
    city,
    count(*) as sessions,
    {% for step in steps -%}
        sum(reached_{{ step }}) as sessions_{{ step }},
    {% endfor -%}
    sum(reached_{{ steps[-1] }}) * 1.0 / nullif(count(*), 0) as conversion_rate,
{% for step in steps[1:] -%}
    sum(reached_{{ step }}) * 1.0 / nullif(sum(reached_{{ steps[loop.index0] }}), 0) as step_rate_{{ step }}{{ "," if not loop.last }}
{% endfor %}
from sessions
group by session_date, device_platform, city
