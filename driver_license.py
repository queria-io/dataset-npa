"""警察庁 運転免許統計の運転免許保有者数と、申請による取消・運転経歴証明書の件数の取得・整形。

警察庁が年1回公表する「運転免許統計」の補足資料１（Excel）から、種類別運転免許保有者数の
都道府県別の表（第1〜3表 = 男・女・計）と年齢別の表（第4〜6表 = 男・女・計）を取り出し、
表×行×免許の種類の縦持ち CSV にする。ファイルの URL は掲載ページのリンクから引くので、
新しい年版は掲載されれば取り込まれる。

「運転免許統計」の本体（Excel）からは、都道府県別の申請取消件数と運転経歴証明書交付件数の表を取り出し、
表×行の CSV にする。年齢の列（65歳以上・70歳以上…）は内数のまま残す。

取得したファイルの URL・sha256・取得時刻などを NDJSON に残し、各行に元のファイルの sha256 を持たせる。

保有者は上位の免許の欄に1回だけ数えられているので、原典の小計・合計は内訳の和と一致する。
行・列・男女・表どうしの和がすべて合うことを年ごとに確かめ、合わなければ止める。
申請取消件数と運転経歴証明書交付件数の表も、管区の小計と合計が内訳の和に等しいことを確かめる。
"""

import csv
import json
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urljoin

import openpyxl
import xlrd

from shared.fetch import fetch, fetch_file, replacing

PAGE_URL = "https://www.npa.go.jp/publications/statistics/koutsuu/menkyo.html"
USER_AGENT = "Mozilla/5.0"

# ファイル名は 本体が r07main.xlsx・r05_main.xlsx・h28_main.xls、補足資料１が r07sub1.xlsx など。
# 正誤表（…main-seigo2.xlsx、…sub1-seigo.xlsx）は含めない
FILE_LINK = r'href="([^"]*/([hr])(\d{{2}})_?{document}\.xlsx?)"'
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

# 本体の都道府県別の表の題に入る件数の名前。見出しの列名も同じ
SURRENDER_ITEMS = ("申請取消件数", "運転経歴証明書交付件数")
SURRENDER_AGE_COLUMNS = ["65歳以上", "70歳以上", "75歳以上", "80歳以上", "85歳以上"]
# 管区 -> 行の見出し。北海道は方面別で、警視庁は管区に属さず小計が無い
REGIONS = {
    "北海道": ["道本部", "函館", "旭川", "釧路", "北見"],
    "東北": ["青森", "岩手", "宮城", "秋田", "山形", "福島"],
    "警視庁": ["警視庁"],
    "関東": ["茨城", "栃木", "群馬", "埼玉", "千葉", "神奈川", "新潟", "山梨", "長野", "静岡"],
    "中部": ["富山", "石川", "福井", "岐阜", "愛知", "三重"],
    "近畿": ["滋賀", "京都", "大阪", "兵庫", "奈良", "和歌山"],
    "中国": ["鳥取", "島根", "岡山", "広島", "山口"],
    "四国": ["徳島", "香川", "愛媛", "高知"],
    "九州": ["福岡", "佐賀", "長崎", "熊本", "大分", "宮崎", "鹿児島", "沖縄"],
}

SURRENDER_COLUMNS = [
    "year", "item", "region", "row_label",
    "total", "age_65_and_over", "age_70_and_over", "age_75_and_over", "age_80_and_over", "age_85_and_over",
    "source_sha256",
]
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


def _surrender_rows() -> list[tuple[str, str]]:
    """都道府県別の表に並ぶ (管区, 行の見出し)"""
    rows = []
    for region, labels in REGIONS.items():
        rows += [(region, label) for label in labels]
        if labels != [region]:
            rows.append((region, "小計"))
    return [*rows, ("合計", "合計")]


def _find_surrender_table(sheets: dict[str, list[list[object]]], item: str, era_year: str) -> list[list[object]]:
    """表題の行より下を返す。シート名は年で違うので表題で探す"""
    title = re.compile(rf"[アイ]{era_year}中の都道府県別{item}")
    found = [
        rows[i + 1:]
        for rows in sheets.values()
        for i, row in enumerate(rows[:3])
        if title.fullmatch("".join(_text(c) for c in row))
    ]
    if len(found) != 1:
        raise ValueError(f"{era_year}: 都道府県別{item}の表が {len(found)} 個ある")
    return found[0]


def _parse_surrenders(rows: list[list[object]], item: str, where: str) -> list[list]:
    # 左端に行番号の列がある年と無い年があるので、件数の見出しの位置を基準にする
    start = next(i for i, row in enumerate(rows) if item in map(_text, row))
    first = [_text(c) for c in rows[start]].index(item)
    # 件数の列と構成率の列が交互に並ぶ
    columns = [first, *range(first + 1, first + 1 + 2 * len(SURRENDER_AGE_COLUMNS), 2)]
    header = [[_text(row[c]) for c in columns[1:]] for row in rows[start + 1:start + 3]]
    if SURRENDER_AGE_COLUMNS not in header:
        raise ValueError(f"{where}: 年齢の見出しが想定と違う: {header}")

    expected = _surrender_rows()
    body = [row for row in rows[start + 1:] if isinstance(row[first], (int, float))]
    labels = [_text(row[first - 1]) or _text(row[first - 2]) for row in body]
    if labels != [label for _, label in expected]:
        raise ValueError(f"{where}: 行の見出しが想定と違う: {labels}")
    parsed = [[region, label, *(_count(row[c]) for c in columns)] for (region, label), row in zip(expected, body)]
    _check_surrenders(parsed, where)
    return parsed


def _check_surrenders(parsed: list[list], where: str) -> None:
    """年齢の列が内数になっていることと、小計・合計が内訳の和に等しいことを確かめる"""
    for region, label, *counts in parsed:
        if counts != sorted(counts, reverse=True) or counts[-1] < 0:
            raise ValueError(f"{where}: {region} {label} の年齢別の数が内数になっていない: {counts}")

    details = [row for row in parsed if row[1] not in ("小計", "合計")]
    for region, label, *counts in parsed:
        if label in ("小計", "合計"):
            parts = [row[2:] for row in details if label == "合計" or row[0] == region]
            if counts != [sum(column) for column in zip(*parts)]:
                raise ValueError(f"{where}: {region} の{label}が内訳の和と違う")


def _parse_surrenders_year(path: Path, year: int, era_year: str) -> list[list]:
    sheets = _sheets(path)
    return [
        [year, item, *row]
        for item in SURRENDER_ITEMS
        for row in _parse_surrenders(_find_surrender_table(sheets, item, era_year), item, f"{year} 都道府県別{item}")
    ]


def _year(era: str, number: str) -> int:
    return ERA_OFFSET[era] + (1 if number == "元" else int(number))


def _files(page: str, document: str) -> dict[int, tuple[str, str]]:
    """掲載ページのリンクから、本体（main）か補足資料１（sub1）の 年 -> (URL, 和暦の年) を引く"""
    page = unicodedata.normalize("NFKC", page)
    files = {}
    for href, letter, n in re.findall(FILE_LINK.format(document=document), page):
        era, number = ERA_NAME[letter], "元" if int(n) == 1 else str(int(n))
        files[_year(era, number)] = (urljoin(PAGE_URL, href), f"{era}{number}年")
    editions = {_year(era, number) for era, number in EDITION_HEADING.findall(page)}
    if not editions or set(files) != editions:
        raise ValueError(f"年版の見出しと {document} のリンクが合わない: {sorted(editions)} / {sorted(files)}")
    return files


def _write_csv(path: Path, columns: list[str], rows: list[list]) -> None:
    with replacing(path) as partial, partial.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)


def download_and_normalize(holders_path: Path, surrenders_path: Path, source_files_path: Path) -> tuple[int, int]:
    folder = holders_path.parent / "driver_license"
    folder.mkdir(exist_ok=True)
    page = fetch(PAGE_URL, user_agent=USER_AGENT).decode("utf-8")

    sources = []

    def collect(document: str, title: str, parse: Callable[[Path, int, str], list[list]]) -> list[list]:
        rows = []
        for year, (url, era_year) in sorted(_files(page, document).items()):
            path = folder / url.rsplit("/", 1)[1]
            source = fetch_file(url, path, user_agent=USER_AGENT)
            sources.append({"file": path.name, "title": f"運転免許統計（{era_year}版）{title}", "page_url": PAGE_URL, **source})
            year_rows = [[*row, source["sha256"]] for row in parse(path, year, era_year)]
            print(f"  {document} {year}: {len(year_rows)} rows")
            rows.extend(year_rows)
        return rows

    holders = collect("sub1", "補足資料1", _parse_year)
    surrenders = collect("main", "", _parse_surrenders_year)

    with replacing(source_files_path) as partial, partial.open("w", encoding="utf-8") as f:
        f.writelines(json.dumps(source, ensure_ascii=False) + "\n" for source in sources)
    _write_csv(holders_path, OUTPUT_COLUMNS, holders)
    _write_csv(surrenders_path, SURRENDER_COLUMNS, surrenders)
    return len(holders), len(surrenders)
