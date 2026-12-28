{# 全国の警察署。1警察署で1行。 #}

{{ config(materialized='table') }}

select
    name,
    name_kana,
    headquarters_code,
    headquarters,
    station_number,
    prefecture_code,
    prefecture,
    local_government_code,
    postal_code,
    address,
    phone,
    latitude,
    longitude,
    geometry,
    coordinates_level,
    jurisdiction,
    note,
    as_of,
    source_url
from {{ ref('stg_police_stations') }}
left join {{ ref('int_facility_location') }} using (address)
order by headquarters_code, station_number
