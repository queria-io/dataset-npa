{# 都道府県別の表（第1・2表 = 男・女）から内訳の行だけを取り出し、JIS の都道府県コードを付ける。
   男女計・小計・合計は内訳の和と一致することを取得時に確かめているので落とす。
   原表は都道府県警察の並びで、東京都は「警視庁」と書かれている。 #}

with prefectures as (
    select
        unnest([
            '北海道', '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
            '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
            '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県',
            '静岡県', '愛知県', '三重県', '滋賀県', '京都府', '大阪府', '兵庫県',
            '奈良県', '和歌山県', '鳥取県', '島根県', '岡山県', '広島県', '山口県',
            '徳島県', '香川県', '愛媛県', '高知県', '福岡県', '佐賀県', '長崎県',
            '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県'
        ]) as prefecture,
        unnest(range(1, 48)) as n
)

select
    h.year,
    case
        when p.n is null then error('都道府県名が想定と違う: ' || h.row_label)
        else lpad(p.n::varchar, 2, '0')
    end as prefecture_code,
    p.prefecture,
    h.sex,
    h.license_class,
    h.license_type,
    h.holders as holder_count,
    h.source_sha256
from {{ ref('raw_driver_license_holders') }} as h
left join prefectures as p
    on p.prefecture = if(h.row_label = '警視庁', '東京都', h.row_label)
where h.table_number in (1, 2)
    and h.row_label <> '合計'
    and h.license_type not in ('小計', '合計')
