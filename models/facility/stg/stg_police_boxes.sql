{# 列名と型を付け、所在地を都道府県からの表記にそろえる。 #}

select
    {{ facility_text('"名称"') }} as name,
    {{ facility_text('"交番・駐在所頭名（フリガナ）"') }} as name_kana,
    {{ facility_text('"交番・駐在所の別"') }} as kind,
    {{ facility_text('"警察署名称"') }} as police_station,
    {{ prefecture_code('"都道府県名"') }} as prefecture_code,
    "都道府県名" as prefecture,
    {{ facility_postal_code('"郵便番号"') }} as postal_code,
    {{ facility_address('"都道府県名"', '"郡"', '"市区町村"', '"全体表記"') }} as address,
    {{ facility_phone('"電話番号"') }} as phone,
    "基準日"::date as as_of,
    "出典" as source_url
from {{ ref('raw_police_boxes') }}
