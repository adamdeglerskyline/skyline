{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if target.type == 'athena' and custom_schema_name is not none -%}
        skyline_{{ custom_schema_name | trim }}
    {%- elif custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ target.schema }}_{{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
