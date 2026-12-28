{# 警察署と交番・駐在所の所在地。所在地ごとに 1 行。
   Python モデル（int_facility_geocode）は ephemeral の stg を ref できないので、ここで受ける。 #}

{{ config(materialized='table') }}

select address from {{ ref('stg_police_stations') }} where address is not null
union
select address from {{ ref('stg_police_boxes') }} where address is not null
order by address
