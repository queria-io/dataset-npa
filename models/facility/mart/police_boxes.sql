{# 全国の交番・駐在所。1施設で1行。
   警察署名は一覧の間で字体が違うものがあるので、字体をそろえて警察署の一覧と突き合わせ、police_stations の name と同じ表記にする。 #}

{{ config(materialized='table') }}

select
    b.name,
    b.name_kana,
    b.kind,
    coalesce(s.name, b.police_station) as police_station,
    b.prefecture_code,
    b.prefecture,
    l.local_government_code,
    b.postal_code,
    b.address,
    b.phone,
    l.latitude,
    l.longitude,
    l.geometry,
    l.coordinates_level,
    b.as_of,
    b.source_url
from {{ ref('stg_police_boxes') }} as b
left join {{ ref('stg_police_stations') }} as s
    on s.prefecture_code = b.prefecture_code
    and {{ police_station_key('s.name') }} = {{ police_station_key('b.police_station') }}
left join {{ ref('int_facility_location') }} as l on l.address = b.address
order by b.prefecture_code, police_station, b.name
