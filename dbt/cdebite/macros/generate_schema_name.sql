{#- Use the custom schema name as-is (staging, intermediate, marts) instead of
    prefixing it with the target schema, so prod schemas are STAGING / MARTS. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}{{ target.schema | trim }}
    {%- else -%}{{ custom_schema_name | trim }}{%- endif -%}
{%- endmacro %}
