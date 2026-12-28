{# 都道府県名から JIS X 0401 の都道府県コード（2桁）を求める。名前が一覧に無ければ止まる。 #}
{% macro prefecture_code(name) -%}
    {%- set names = [
        '北海道', '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県',
        '茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県',
        '新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県',
        '静岡県', '愛知県', '三重県', '滋賀県', '京都府', '大阪府', '兵庫県',
        '奈良県', '和歌山県', '鳥取県', '島根県', '岡山県', '広島県', '山口県',
        '徳島県', '香川県', '愛媛県', '高知県', '福岡県', '佐賀県', '長崎県',
        '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県'
    ] -%}
    lpad(
        coalesce(
            list_position({{ names }}, {{ name }}),
            error('都道府県名が想定と違う: ' || coalesce({{ name }}, 'NULL'))
        )::varchar,
        2, '0'
    )
{%- endmacro %}

{# 文字列の前後の空白を除き、互換漢字（塚の異体字 U+FA10 など）を通常の字にそろえる。空なら NULL。 #}
{% macro facility_text(column) -%}
    nullif(regexp_replace(nfc_normalize({{ column }}), '^\s+|\s+$', '', 'g'), '')
{%- endmacro %}

{# 都道府県から始まる所在地。原典の表記が郡を省いているときは補う。市区町村が空の行は所在地でない注記なので NULL。 #}
{% macro facility_address(prefecture, county, municipality, address) -%}
    case
        when {{ facility_text(municipality) }} is not null
        then {{ prefecture }}
            || case when starts_with({{ address }}, {{ county }}) then '' else coalesce({{ county }}, '') end
            || {{ facility_text(address) }}
    end
{%- endmacro %}

{# 7桁の郵便番号。数値で入っていて先頭の 0 が落ちた値は補う。 #}
{% macro facility_postal_code(column) -%}
    case
        when regexp_matches(regexp_replace({{ column }}, '\D', '', 'g'), '^\d{5,7}$')
        then lpad(regexp_replace({{ column }}, '\D', '', 'g'), 7, '0')
    end
{%- endmacro %}

{# 電話番号の区切りを半角のハイフンにそろえる。 #}
{% macro facility_phone(column) -%}
    nullif(regexp_replace(trim({{ column }}), '[ｰ—‐−ー－]', '-', 'g'), '')
{%- endmacro %}

{# 一覧の間で違う字体（麴町と麹町、飛驒と飛騨、駒ケ根と駒ヶ根）をそろえた、突き合わせ用の警察署名。 #}
{% macro police_station_key(column) -%}
    translate({{ column }}, '麴驒ヶ', '麹騨ケ')
{%- endmacro %}
