{# 運転免許保有者数の表の元になった Excel。1ファイル1行。 #}

{{ config(materialized='table') }}

select * from {{ ref('stg_driver_license_source_files') }}
