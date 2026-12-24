{# 年齢別の表（第4・5表 = 男・女）から内訳の行だけを取り出し、年齢階級の下限と上限を付ける。
   男女計・小計・合計は内訳の和と一致することを取得時に確かめているので落とす。 #}

select
    year,
    row_label as age_group,
    regexp_extract(row_label, '^\d+')::integer as min_age,
    nullif(regexp_extract(row_label, '-(\d+)$', 1), '')::integer as max_age,
    sex,
    license_class,
    license_type,
    holders as holder_count,
    source_sha256
from {{ ref('raw_driver_license_holders') }}
where table_number in (4, 5)
    and row_label <> '合計'
    and license_type not in ('小計', '合計')
