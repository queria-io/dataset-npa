{# 都道府県別の申請取消件数と運転経歴証明書交付件数を、都道府県×年齢階級の行にそろえる。
   原表の年齢の列は「65歳以上」「70歳以上」…の内数なので、隣の列との差をとって重ならない階級にする。
   北海道は方面別の5行を合計する。小計・合計は内訳の和と一致することを取得時に確かめているので落とす。 #}

with prefectures as (
    select
        year,
        item,
        case
            when region = '北海道' then '北海道'
            when row_label = '警視庁' then '東京都'
            when row_label in ('京都', '大阪') then row_label || '府'
            else row_label || '県'
        end as prefecture,
        source_sha256,
        sum(total) as total,
        sum(age_65_and_over) as age_65_and_over,
        sum(age_70_and_over) as age_70_and_over,
        sum(age_75_and_over) as age_75_and_over,
        sum(age_80_and_over) as age_80_and_over,
        sum(age_85_and_over) as age_85_and_over
    from {{ ref('raw_driver_license_surrenders') }}
    where row_label not in ('小計', '合計')
    group by all
)

select
    p.year,
    p.item,
    p.prefecture,
    a.age_group,
    a.min_age,
    a.max_age,
    a.n::integer as n,
    p.source_sha256
from prefectures as p
cross join lateral (
    values
        ('65歳未満', null, 64, p.total - p.age_65_and_over),
        ('65-69', 65, 69, p.age_65_and_over - p.age_70_and_over),
        ('70-74', 70, 74, p.age_70_and_over - p.age_75_and_over),
        ('75-79', 75, 79, p.age_75_and_over - p.age_80_and_over),
        ('80-84', 80, 84, p.age_80_and_over - p.age_85_and_over),
        ('85歳以上', 85, null, p.age_85_and_over)
) as a(age_group, min_age, max_age, n)
