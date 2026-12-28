{# 所在地ごとの座標と市区町村コード。座標が市区町村より粗いときは、施設の位置と言えないので NULL にする。
   市区町村コードは原典にもあるが、同名の別の市町村のコード（山梨県南部町に青森県南部町など）が混じるので、
   所在地から求めた値を使う。 #}

select
    address,
    local_government_code,
    if(coordinates_level in ('prefecture', 'city'), null, latitude) as latitude,
    if(coordinates_level in ('prefecture', 'city'), null, longitude) as longitude,
    if(coordinates_level in ('prefecture', 'city'), null, st_point(longitude, latitude)) as geometry,
    coordinates_level
from {{ ref('int_facility_geocode') }}
