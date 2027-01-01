{# 運転免許統計の本体と補足資料１を取得した記録。main.py が .queria/npa_driver_license_source_files.ndjson に書いたものをそのまま読む。 #}

select *
from read_json(
    '.queria/npa_driver_license_source_files.ndjson',
    format='newline_delimited',
    columns={
        'file': 'VARCHAR',
        'title': 'VARCHAR',
        'page_url': 'VARCHAR',
        'url': 'VARCHAR',
        'sha256': 'VARCHAR',
        'bytes': 'BIGINT',
        'media_type': 'VARCHAR',
        'retrieved_at': 'VARCHAR',
        'etag': 'VARCHAR',
        'last_modified': 'VARCHAR'
    }
)
