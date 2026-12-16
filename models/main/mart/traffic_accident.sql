{# 交通事故の発生地点（ポイント）。コード列に名称を付与し、緯度経度から geometry を生成する。
   警察の都道府県コードを code.prefecture と結合して JIS に変換し、市区町村コード（標準地域コードの下 3 桁）と合わせて
   全国地方公共団体コード（6 桁）を作る。 #}

{# dbt は一時テーブルに書いてから改名するため、書き込み中だけスキーマの設定を変える。
   並列書き込みで離れた地点が同じ行グループに入らないようにする。 #}
{{ config(
    materialized='table',
    pre_hook=[
        "SET threads = 1",
        "CALL npa.set_option('parquet_row_group_size', 8192, schema => 'main')",
    ],
    post_hook=[
        "CALL npa.set_option('parquet_row_group_size', 122880, schema => 'main')",
        "RESET threads",
    ],
) }}

with accidents as (
    select
        a.*,
        p.prefecture,
        p.prefecture_code || a.city_code as jis_city_code
    from {{ ref('stg_traffic_accident') }} as a
    left join {{ ref('prefecture') }} as p
        on a.prefecture_code = p.police_prefecture_code
)

select
    accident_id,
    prefecture_code,
    prefecture,
    police_station_code,
    accident_number,
    accident_type_code,
    {{ accident_type_name('accident_type_code') }} as accident_type,
    fatalities,
    injuries,
    city_code,
    {{ local_government_code('jis_city_code') }} as lg_code,
    occurred_date,
    occurred_at,
    occurred_year,
    occurred_month,
    occurred_day,
    occurred_hour,
    occurred_minute,
    day_of_week_code,
    {{ day_of_week_name('day_of_week_code') }} as day_of_week,
    holiday_code,
    {{ holiday_name('holiday_code') }} as holiday,
    day_night_code,
    {{ day_night_name('day_night_code') }} as day_night,
    weather_code,
    {{ weather_name('weather_code') }} as weather,
    terrain_code,
    {{ terrain_name('terrain_code') }} as terrain,
    road_surface_code,
    {{ road_surface_name('road_surface_code') }} as road_surface,
    road_shape_code,
    {{ road_shape_name('road_shape_code') }} as road_shape,
    traffic_signal_code,
    {{ traffic_signal_name('traffic_signal_code') }} as traffic_signal,
    accident_pattern_code,
    {{ accident_pattern_name('accident_pattern_code') }} as accident_pattern,
    latitude,
    longitude,
    ST_Point(longitude, latitude) as geometry
from accidents
order by st_hilbert(
    longitude, latitude,
    {'min_x': 122.0, 'min_y': 20.0, 'max_x': 154.5, 'max_y': 46.0}::box_2d
)
