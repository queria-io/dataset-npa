{# 運転免許統計の各表の元になった Excel。1ファイル1行。 #}

{{ config(materialized='table') }}

select * from {{ ref('stg_driver_license_source_files') }}
