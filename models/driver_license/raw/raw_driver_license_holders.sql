{# 警察庁 運転免許統計 補足資料１の第1〜6表（種類別運転免許保有者数）の生データ。
   main.py が各年版の Excel から .queria/npa_driver_license.csv に、表×行×免許の種類の縦持ちで保存する。
   小計・合計の列、合計の行、男女計の表を含む。 #}

select *
from read_csv(
    '.queria/npa_driver_license.csv',
    header=true,
    columns={
        'year': 'INTEGER',
        'table_number': 'INTEGER',
        'sex': 'VARCHAR',
        'row_label': 'VARCHAR',
        'license_class': 'VARCHAR',
        'license_type': 'VARCHAR',
        'holders': 'INTEGER',
        'source_sha256': 'VARCHAR'
    }
)
