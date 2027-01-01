# 保守

## データ更新手順

main.py が警察庁の公開 CSV（本票、Shift-JIS）と各府県警の犯罪発生情報 CSV、犯罪統計資料の CSV と特殊詐欺の統計の Excel、運転免許統計の Excel、
全国警察施設名称位置等の Excel、警視庁の町丁別認知件数の Excel / CSV を取得して UTF-8 へ正規化し、dbt build で各テーブルを再生成する。ビルドは `bash scripts/build.sh` で実行する（Queria に公開する）。

警察署と交番・駐在所の所在地（約 1.3 万件）は、ビルドのたびに Queria の geocoder で座標にする。Sync は GitHub OIDC で短期トークンを取得する。手元では環境変数 `QUERIA_API_KEY` を使う。
無いとビルドは止まる。
