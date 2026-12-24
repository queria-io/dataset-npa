"""警察庁 運転免許統計（補足資料１）の運転免許保有者数の取得・整形。

警察庁が年1回公表する「運転免許統計」の補足資料１（Excel）から、種類別運転免許保有者数の
都道府県別の表（第1〜3表 = 男・女・計）と年齢別の表（第4〜6表 = 男・女・計）を取り出し、
表×行×免許の種類の縦持ち CSV にする。ファイルの URL は掲載ページのリンクから引くので、
新しい年版は掲載されれば取り込まれる。
取得したファイルの URL・sha256・取得時刻などを NDJSON に残し、各行に元のファイルの sha256 を持たせる。

保有者は上位の免許の欄に1回だけ数えられているので、原典の小計・合計は内訳の和と一致する。
行・列・男女・表どうしの和がすべて合うことを年ごとに確かめ、合わなければ止める。
"""

import csv
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

import openpyxl
import xlrd

from shared.fetch import fetch, fetch_file, replacing

PAGE_URL = "https://www.npa.go.jp/publications/statistics/koutsuu/menkyo.html"
USER_AGENT = "Mozilla/5.0"

# 補足資料１のファイル名（r07sub1.xlsx、r05_sub1.xlsx、h28_sub1.xls）。正誤表（…sub1-seigo.xlsx）は含めない
FILE_LINK = re.compile(r'href="([^"]*/([hr])(\d{2})_?sub1\.xlsx?)"')
# 年版の見出し（「令和７年版（2026年６月24日掲載）」）。リンクを拾い損ねた年版を見つけるのに使う
EDITION_HEADING = re.compile(r"<h2[^>]*>(平成|令和)(元|\d+)年版")
ERA_OFFSET = {"平成": 1988, "令和": 2018}
ERA_NAME = {"h": "平成", "r": "令和"}

# 表番号 -> (シート名, 表題, 男女)。シート名は前後に空白の付く年がある
TABLES = {
    1: ("1県・男", "都道府県別・種類別運転免許保有者数(男)", "男"),
    2: ("2県・女", "都道府県別・種類別運転免許保有者数(女)", "女"),
    3: ("3県・計", "都道府県別・種類別運転免許保有者数(計)", "計"),
    4: ("4年齢・男", "年齢別・種類別運転免許保有者数(男)", "男"),
    5: ("5年齢・女", "年齢別・種類別運転免許保有者数(女)", "女"),
    6: ("6年齢・計", "年齢別・種類別運転免許保有者数(計)", "計"),
}
PREFECTURE_TABLES, AGE_TABLES = (1, 2, 3), (4, 5, 6)

SECOND_CLASS = ["大型", "中型", "普通", "大型特殊", "牽引", "小計"]
# 準中型は2017年3月に新設された免許で、2016年版までは列が無い
FIRST_CLASS = ["大型", "中型", "準中型", "普通", "大型特殊", "大型二輪", "普通二輪", "小型特殊", "原付", "小計"]
SEMI_MEDIUM_SINCE = 2017

AGE_GROUPS = [f"{age}-{age + 4 if age > 16 else 19}" for age in (16, *range(20, 85, 5))] + ["85歳以上"]
# 年齢階級の下に並ぶ再掲の行（2016年版から）
AGE_RECAPS = {"65歳以上", "70歳以上", "75歳以上", "80歳以上"}
PREFECTURE_COUNT = 47

OUTPUT_COLUMNS = ["year", "table_number", "sex", "row_label", "license_class", "license_type", "holders", "source_sha256"]

# (行の見出し, 免許の区分, 免許の種類) -> 人数
Cells = dict[tuple[str, str, str], int]


def _text(value: object) -> str:
    """全角・半角と空白の揺れをそろえた文字列"""
    return "" if value is None else re.sub(r"\s", "", unicodedata.normalize("NFKC", str(value)))


def _count(value: object) -> int:
    # 免許を取れない年齢の欄は「-」
    if value == "-":
        return 0
    if isinstance(value, (int, float)) and value == int(value):
        return int(value)
    raise ValueError(f"人数が整数でない: {value!r}")


def _sheets(path: Path) -> dict[str, list[list[object]]]:
    if path.suffix == ".xls":
        book = xlrd.open_workbook(path)
        return {_text(s.name): [s.row_values(r) for r in range(s.nrows)] for s in book.sheets()}
    book = openpyxl.load_workbook(path, data_only=True)
    return {_text(s.title): [list(row) for row in s.iter_rows(values_only=True)] for s in book.worksheets}


def _columns(year: int) -> list[tuple[str, str]]:
    first = [t for t in FIRST_CLASS if t != "準中型" or year >= SEMI_MEDIUM_SINCE]
    return [("第二種免許", t) for t in SECOND_CLASS] + [("第一種免許", t) for t in first] + [("合計", "合計")]


def _parse_table(rows: list[list[object]], number: int, year: int, era_year: str) -> Cells:
    _, title, _ = TABLES[number]
    heading = "".join(_text(c) for c in rows[0])
    if heading != f"{number}{title}{era_year}末現在":
        raise ValueError(f"{year} 第{number}表: 表題が想定と違う: {heading!r}")

    # 「合計」の右に検算用の列や空の列が残っている年がある
    columns = _columns(year)
    types = [_text(c) for c in rows[2][1:len(columns) + 1]]
    classes = [_text(c) for c in rows[1][1:len(columns) + 1]]
    expected_classes = [""] * len(columns)
    expected_classes[0], expected_classes[len(SECOND_CLASS)] = "第二種免許", "第一種免許"
    if types != [t for _, t in columns] or classes != expected_classes:
        raise ValueError(f"{year} 第{number}表: 見出しが想定と違う: {classes} {types}")

    cells: Cells = {}
    for row in rows[3:]:
        label = _text(row[0])
        if label == "" or label.startswith("(注)") or label in AGE_RECAPS:
            continue
        if (label, *columns[0]) in cells:
            raise ValueError(f"{year} 第{number}表: 行が重複している: {label}")
        for column, value in zip(columns, row[1:len(columns) + 1], strict=True):
            cells[(label, *column)] = _count(value)
    return cells


def _labels(cells: Cells) -> list[str]:
    return list(dict.fromkeys(label for label, _, _ in cells))


def _check_table(cells: Cells, where: str) -> None:
    """行の小計・合計と、合計の行が内訳の和に等しいことを確かめる"""
    labels = _labels(cells)
    for label in labels:
        subtotals = 0
        for license_class in ("第二種免許", "第一種免許"):
            parts = sum(n for (l, c, t), n in cells.items() if l == label and c == license_class and t != "小計")
            if parts != cells[(label, license_class, "小計")]:
                raise ValueError(f"{where}: {label} の{license_class}の小計が内訳の和と違う")
            subtotals += parts
        if subtotals != cells[(label, "合計", "合計")]:
            raise ValueError(f"{where}: {label} の合計が小計の和と違う")
    for (label, *column), total in cells.items():
        if label == "合計" and total != sum(cells[(l, *column)] for l in labels if l != "合計"):
            raise ValueError(f"{where}: {column} の合計の行が内訳の和と違う")


def _parse_year(path: Path, year: int, era_year: str) -> list[list]:
    sheets = _sheets(path)
    tables = {n: _parse_table(sheets[sheet], n, year, era_year) for n, (sheet, _, _) in TABLES.items()}

    for number, cells in tables.items():
        labels = _labels(cells)
        if number in AGE_TABLES and labels != [*AGE_GROUPS, "合計"]:
            raise ValueError(f"{year} 第{number}表: 年齢階級が想定と違う: {labels}")
        if number in PREFECTURE_TABLES and (len(labels) != PREFECTURE_COUNT + 1 or labels[-1] != "合計"):
            raise ValueError(f"{year} 第{number}表: 都道府県の行が揃っていない: {labels}")
        _check_table(cells, f"{year} 第{number}表")

    for male, female, both in (PREFECTURE_TABLES, AGE_TABLES):
        if {k: n + tables[female][k] for k, n in tables[male].items()} != tables[both]:
            raise ValueError(f"{year}: 第{male}表と第{female}表の和が第{both}表と違う")
    for by_prefecture, by_age in zip(PREFECTURE_TABLES, AGE_TABLES):
        for column in _columns(year):
            if tables[by_prefecture][("合計", *column)] != tables[by_age][("合計", *column)]:
                raise ValueError(f"{year}: 第{by_prefecture}表と第{by_age}表の{column}の合計が違う")

    return [
        [year, number, TABLES[number][2], label, license_class, license_type, n]
        for number, cells in tables.items()
        for (label, license_class, license_type), n in cells.items()
    ]


def _year(era: str, number: str) -> int:
    return ERA_OFFSET[era] + (1 if number == "元" else int(number))


def _files(page: str) -> dict[int, tuple[str, str]]:
    """掲載ページのリンクから 年 -> (URL, 和暦の年) を引く"""
    page = unicodedata.normalize("NFKC", page)
    files = {}
    for href, letter, n in FILE_LINK.findall(page):
        era, number = ERA_NAME[letter], "元" if int(n) == 1 else str(int(n))
        files[_year(era, number)] = (urljoin(PAGE_URL, href), f"{era}{number}年")
    editions = {_year(era, number) for era, number in EDITION_HEADING.findall(page)}
    if not editions or set(files) != editions:
        raise ValueError(f"年版の見出しと補足資料１のリンクが合わない: {sorted(editions)} / {sorted(files)}")
    return files


def download_and_normalize(csv_path: Path, source_files_path: Path) -> int:
    folder = csv_path.parent / "driver_license"
    folder.mkdir(exist_ok=True)

    rows, sources = [], []
    for year, (url, era_year) in sorted(_files(fetch(PAGE_URL, user_agent=USER_AGENT).decode("utf-8")).items()):
        path = folder / url.rsplit("/", 1)[1]
        source = fetch_file(url, path, user_agent=USER_AGENT)
        sources.append({"file": path.name, "title": f"運転免許統計（{era_year}版）補足資料1", "page_url": PAGE_URL, **source})
        year_rows = [[*row, source["sha256"]] for row in _parse_year(path, year, era_year)]
        print(f"  {year}: {len(year_rows)} rows")
        rows.extend(year_rows)

    with replacing(source_files_path) as partial, partial.open("w", encoding="utf-8") as f:
        f.writelines(json.dumps(source, ensure_ascii=False) + "\n" for source in sources)
    with replacing(csv_path) as partial, partial.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(OUTPUT_COLUMNS)
        writer.writerows(rows)
    return len(rows)
