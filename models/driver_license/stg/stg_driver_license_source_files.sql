{# 取得の記録の型と列名をそろえる。1ファイル1行。 #}

select
    file,
    title,
    page_url,
    url as source_url,
    sha256,
    bytes,
    media_type,
    retrieved_at::timestamptz as retrieved_at,
    etag,
    last_modified
from {{ ref('raw_driver_license_source_files') }}
