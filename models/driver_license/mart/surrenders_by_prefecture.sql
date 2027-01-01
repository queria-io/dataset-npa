{# 都道府県別・年齢階級別の、申請による運転免許の取消件数と運転経歴証明書の交付件数（年間）。
   1年×1都道府県×1年齢階級で1行。都道府県コードは holders_by_prefecture と同じ名前で引く。 #}

{{ config(materialized='table') }}

with prefectures as (
    select distinct prefecture, prefecture_code
    from {{ ref('stg_driver_license_holders_by_prefecture') }}
)

select
    s.year,
    p.prefecture_code,
    s.prefecture,
    s.age_group,
    s.min_age,
    s.max_age,
    s.n as surrenders,
    c.n as driving_history_certificates,
    s.source_sha256
from {{ ref('stg_driver_license_surrenders') }} as s
inner join {{ ref('stg_driver_license_surrenders') }} as c
    on c.item = '運転経歴証明書交付件数'
    and c.year = s.year
    and c.prefecture = s.prefecture
    and c.age_group = s.age_group
left join prefectures as p
    on p.prefecture = s.prefecture
where s.item = '申請取消件数'
order by s.year, p.prefecture_code, s.min_age nulls first
