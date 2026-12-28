{# 列名と型を付け、所在地を都道府県からの表記にそろえる。 #}

select
    {{ facility_text('"名称"') }} as name,
    {{ facility_text('"フリガナ"') }} as name_kana,
    lpad("警察本部番号", 3, '0') as headquarters_code,
    {{ facility_text('"警察本部名称"') }} as headquarters,
    lpad("警察署番号", 2, '0') as station_number,
    {{ prefecture_code('"都道府県"') }} as prefecture_code,
    "都道府県" as prefecture,
    {{ facility_postal_code('"郵便番号"') }} as postal_code,
    {{ facility_address('"都道府県"', '"郡"', '"市区町村"', '"全体表記"') }} as address,
    {{ facility_phone('"電話番号"') }} as phone,
    {{ facility_text('"管轄区域"') }} as jurisdiction,
    {{ facility_text('"備考"') }} as note,
    "基準日"::date as as_of,
    "出典" as source_url
from {{ ref('raw_police_stations') }}
