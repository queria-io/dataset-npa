"""警察庁関連オープンデータの取得 + dbt ビルド。

1. honhyo: 警察庁公開の年別本票 CSV を取得し、緯度経度付きの交通事故レコードを
           正規化した UTF-8 CSV へ整形する。
2. crime:  都道府県警察公開の犯罪発生情報（街頭犯罪7手口）を取得し、
           統合した UTF-8 CSV へ整形する。
3. crime_stats: 警察庁 犯罪統計資料（確定値）の都道府県別表を取得し、
           罪種×地域の縦持ち CSV へ整形する。
4. fraud_stats: 警察庁 特殊詐欺の認知・検挙状況等の手口別・月別表を取得し、
           手口×年月の CSV へ整形する。
5. town_crime: 警視庁の町丁別、罪種別及び手口別認知件数（年累計）を取得し、
           年×町丁字の CSV へ整形する。
6. driver_license: 警察庁 運転免許統計から種類別の免許保有者数の表と、都道府県別の
           申請取消件数・運転経歴証明書交付件数の表を取得し、CSV へ整形する。
7. facilities: 警察庁 全国警察施設名称位置等の警察署と交番・駐在所の一覧を取得し、
           値を変えずに CSV へ保存する。
8. dbt:    dbt ビルド。警察署と交番・駐在所の所在地は、途中で geocoder を呼んで座標にする。
"""

import logging
from pathlib import Path

from dbt.cli.main import dbtRunner

import crime
import crime_stats
import driver_license
import facilities
import fraud_stats
import honhyo
import town_crime

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("pipelines")

WORK_DIR = Path(".queria")
CSV_PATH = WORK_DIR / "npa_honhyo.csv"
CRIME_CSV_PATH = WORK_DIR / "npa_crime.csv"
CRIME_STATS_CSV_PATH = WORK_DIR / "npa_crime_stats.csv"
FRAUD_STATS_CSV_PATH = WORK_DIR / "npa_fraud_stats.csv"
TOWN_CRIME_CSV_PATH = WORK_DIR / "npa_town_crime.csv"
DRIVER_LICENSE_CSV_PATH = WORK_DIR / "npa_driver_license.csv"
DRIVER_LICENSE_SURRENDERS_CSV_PATH = WORK_DIR / "npa_driver_license_surrenders.csv"
DRIVER_LICENSE_SOURCE_FILES_PATH = WORK_DIR / "npa_driver_license_source_files.ndjson"
POLICE_STATIONS_CSV_PATH = WORK_DIR / "npa_police_stations.csv"
POLICE_BOXES_CSV_PATH = WORK_DIR / "npa_police_boxes.csv"


def dbt_build() -> None:
    dbt = dbtRunner()
    for cmd in (["deps"], ["run"], ["docs", "generate"]):
        result = dbt.invoke(cmd)
        if not result.success:
            raise SystemExit(f"dbt {cmd[0]} failed")


def main() -> None:
    WORK_DIR.mkdir(exist_ok=True)

    logger.info("1/8: honhyo (交通事故 本票)")
    rows = honhyo.download_and_normalize(CSV_PATH)
    logger.info(f"  npa_honhyo.csv: {rows} rows")

    logger.info("2/8: crime (犯罪発生情報)")
    rows = crime.download_and_normalize(CRIME_CSV_PATH)
    logger.info(f"  npa_crime.csv: {rows} rows")

    logger.info("3/8: crime_stats (犯罪統計資料)")
    rows = crime_stats.download_and_normalize(CRIME_STATS_CSV_PATH)
    logger.info(f"  npa_crime_stats.csv: {rows} rows")

    logger.info("4/8: fraud_stats (特殊詐欺の認知・検挙状況)")
    rows = fraud_stats.download_and_normalize(FRAUD_STATS_CSV_PATH)
    logger.info(f"  npa_fraud_stats.csv: {rows} rows")

    logger.info("5/8: town_crime (警視庁 町丁別認知件数)")
    rows = town_crime.download_and_normalize(TOWN_CRIME_CSV_PATH)
    logger.info(f"  npa_town_crime.csv: {rows} rows")

    logger.info("6/8: driver_license (運転免許統計)")
    holders, surrenders = driver_license.download_and_normalize(
        DRIVER_LICENSE_CSV_PATH, DRIVER_LICENSE_SURRENDERS_CSV_PATH, DRIVER_LICENSE_SOURCE_FILES_PATH
    )
    logger.info(f"  npa_driver_license.csv: {holders} rows, npa_driver_license_surrenders.csv: {surrenders} rows")

    logger.info("7/8: facilities (警察署・交番・駐在所の一覧)")
    stations, boxes = facilities.download_and_normalize(POLICE_STATIONS_CSV_PATH, POLICE_BOXES_CSV_PATH)
    logger.info(f"  npa_police_stations.csv: {stations} rows, npa_police_boxes.csv: {boxes} rows")

    logger.info("8/8: dbt build")
    dbt_build()


if __name__ == "__main__":
    main()
