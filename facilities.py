"""警察庁 全国警察施設名称位置等（警察署、交番・駐在所の一覧）の取得・整形。

警察庁が年1回、4月1日現在で公表する Excel から、警察署と交番・駐在所の一覧をそのまま CSV にする。
ファイルの URL と基準日は掲載ページから引くので、新しい年版は掲載されれば取り込まれる。
同じ内容の CSV も公表されているが、Shift-JIS に無い字（騨の異体字など）が「?」に欠けるので Excel を使う。
"""

import csv
import re
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urljoin

import openpyxl

from shared.fetch import fetch, fetch_file, replacing

PAGE_URL = "https://www.npa.go.jp/about/overview/index.html"
USER_AGENT = "Mozilla/5.0"
AS_OF = re.compile(r"全国警察施設名称位置等\((\d{4})年(\d{1,2})月(\d{1,2})日現在\)")

# 一覧ごとの、ファイル名の終わりと列の見出し
STATIONS = (
    "keisatusyo",
    ["警察本部番号", "警察本部名称", "都道府県", "警察署番号", "頭名", "フリガナ", "名称", "電話番号", "郵便番号",
     "郡", "市区町村", "全国地方公共団体コード", "全体表記", "町又は大字以降", "管轄区域", "備考"],
)
BOXES = (
    "kouban",
    ["都道府県名", "警察署名称", "交番・駐在所頭名", "交番・駐在所頭名（フリガナ）", "交番・駐在所の別", "名称",
     "【名称】○○警察署＋■■交番、△△駐在所", "電話番号", "郵便番号", "郡", "市区町村", "全国地方公共団体コード",
     "全体表記", "町又は大字以降"],
)


def _as_of(page: str) -> date:
    found = AS_OF.search(unicodedata.normalize("NFKC", page))
    if not found:
        raise ValueError("掲載ページに一覧の基準日が見つからない")
    return date(*map(int, found.groups()))


def _file_url(page: str, name: str) -> str:
    urls = set(re.findall(rf'href="([^"]*/R\d+_{name}\.xlsx)"', page))
    if len(urls) != 1:
        raise ValueError(f"{name} の Excel のリンクが 1 つでない: {sorted(urls)}")
    return urljoin(PAGE_URL, urls.pop())


def _rows(path: Path, columns: list[str]) -> list[list[str]]:
    sheets = openpyxl.load_workbook(path, data_only=True, read_only=True).worksheets
    if len(sheets) != 1:
        raise ValueError(f"{path.name}: シートが {len(sheets)} 枚ある")
    header, *rows = [
        ["" if value is None else str(value) for value in row] for row in sheets[0].iter_rows(values_only=True)
    ]
    # 右端に見出しも値も無い列が残っていることがある
    if header[: len(columns)] != columns or any(header[len(columns) :]):
        raise ValueError(f"{path.name}: 見出しが想定と違う: {header}")
    return [row[: len(columns)] for row in rows if any(value.strip() for value in row)]


def download_and_normalize(stations_path: Path, boxes_path: Path) -> tuple[int, int]:
    folder = stations_path.parent / "facilities"
    folder.mkdir(exist_ok=True)
    page = fetch(PAGE_URL, user_agent=USER_AGENT).decode("utf-8")
    as_of = _as_of(page)

    counts = []
    for (name, columns), csv_path in ((STATIONS, stations_path), (BOXES, boxes_path)):
        url = _file_url(page, name)
        path = folder / url.rsplit("/", 1)[1]
        fetch_file(url, path, user_agent=USER_AGENT)
        rows = _rows(path, columns)
        with replacing(csv_path) as partial, partial.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([*columns, "基準日", "出典"])
            writer.writerows([*row, as_of.isoformat(), url] for row in rows)
        counts.append(len(rows))
    return counts[0], counts[1]
