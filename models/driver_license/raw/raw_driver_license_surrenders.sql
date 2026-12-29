{# 警察庁 運転免許統計の都道府県別申請取消件数と都道府県別運転経歴証明書交付件数の生データ。
   main.py が各年版の Excel から .queria/npa_driver_license_surrenders.csv に、表×行で保存する。
   年齢の列は内数（65歳以上は70歳以上を含む）。管区の小計と合計の行を含む。 #}

select *
from read_csv(
    '.queria/npa_driver_license_surrenders.csv',
    header=true,
    columns={
        'year': 'INTEGER',
        'item': 'VARCHAR',
        'region': 'VARCHAR',
        'row_label': 'VARCHAR',
        'total': 'INTEGER',
        'age_65_and_over': 'INTEGER',
        'age_70_and_over': 'INTEGER',
        'age_75_and_over': 'INTEGER',
        'age_80_and_over': 'INTEGER',
        'age_85_and_over': 'INTEGER',
        'source_sha256': 'VARCHAR'
    }
)
