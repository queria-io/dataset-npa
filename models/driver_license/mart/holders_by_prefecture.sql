{# 都道府県別・男女別・免許の種類別の運転免許保有者数（年末現在）。1年×1都道府県×男女×1種類で1行。 #}

{{ config(materialized='table') }}

select
    year,
    prefecture_code,
    prefecture,
    sex,
    license_class,
    license_type,
    holder_count,
    source_sha256
from {{ ref('stg_driver_license_holders_by_prefecture') }}
