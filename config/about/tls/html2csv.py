#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
# HTMLの`<table>`をExcel向けCSVに変換する

## 必要ライブラリ

    pip install beautifulsoup4

## 使い方

| コマンド | 入力 | 出力 |
|---|---|---|
| `python html2csv.py` | `tls_source.html` | `tls.csv` |
| `python html2csv.py in.html out.csv` | `in.html` | `out.csv` |
"""

import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from bs4 import BeautifulSoup
from bs4.element import NavigableString, PreformattedString, Tag

# ## 定数定義
#
# | 定数名 | 値 | 内容 |
# |---|---|---|
# | `SOFT` | `\x01` | ブロック要素の境界(連続しても改行は1つ) |
# | `HARD` | `\x02` | `<br>`による改行(指定した数だけ改行) |
# | `BULLET` | `・` | `<ul>`の行頭記号 |
# | `EXCEL_LIMIT` | `32767` | Excelの1セルの最大文字数 |
# | `FORMULA_LIMIT` | `8192` | Excelの数式の最大文字数 |
# | `LITERAL_LIMIT` | `255` | 数式内の1つの文字列の最大文字数 |
# | `BLOCK_TAGS` | タグ名の集合 | 前後で改行するタグ |
SOFT = "\x01"
HARD = "\x02"
BULLET = "・"
EXCEL_LIMIT = 32767
FORMULA_LIMIT = 8192
LITERAL_LIMIT = 255
BLOCK_TAGS = {"p", "div", "ul", "ol", "li", "dl", "dt", "dd", "table", "tr",
              "blockquote", "pre", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "caption"}


@dataclass
class Cell:
    """
    ## 展開後の1マス

    | メンバ | 型 | 内容 |
    |---|---|---|
    | `text` | `str` | セルの文字列 |
    | `origin` | `bool` | 結合範囲の左上なら`True` |
    | `is_th` | `bool` | `<th>`なら`True` |
    | `source` | `int` | 元のセルの識別番号(結合範囲内は同じ値) |
    """
    text: str = ""
    origin: bool = True
    is_th: bool = False
    source: int = 0


def cell_text(cell):
    """
    ## セル内のHTMLを改行付きテキストに変換する

    | 引数 | 型 | 内容 |
    |---|---|---|
    | `cell` | `Tag` | `<td>`または`<th>` |

    | 戻り値の型 | 内容 |
    |---|---|
    | `str` | 改行を`\\n`(ExcelのCHAR(10))にした文字列 |
    """
    tokens = []

    def walk(node, depth=0, pre=False):
        if isinstance(node, NavigableString):
            # コメントやCDATAなどは除外
            if isinstance(node, PreformattedString):
                return
            text = str(node)
            if pre:
                tokens.append(text.replace("\n", HARD))
                return
            # 日本語の途中のソース改行は、空白を入れずに連結
            text = re.sub(r"(?<=[^\x00-\x7f])[ \t]*[\r\n]\s*(?=[^\x00-\x7f])", "", text)
            tokens.append(re.sub(r"[ \t\r\n\f]+", " ", text))
            return

        name = node.name
        if name in ("script", "style", "template"):
            return
        if name == "br":
            tokens.append(HARD)
            return
        if name == "img":
            tokens.append(node.get("alt", ""))
            return

        # ネストした表は、セルを空白、行を改行で区切る(見出し行も同じ)
        if name == "table":
            rows, _ = parse_table(node)
            lines = (" ".join(c.text for c in row if c.origin and c.text) for row in rows)
            tokens.extend([SOFT, "\n".join(line for line in lines if line), SOFT])
            return

        if name in BLOCK_TAGS:
            tokens.append(SOFT)

        if name in ("ul", "ol"):
            start = str(node.get("start", "1"))
            number = int(start) if start.isdigit() else 1
            for child in node.children:
                if isinstance(child, Tag) and child.name == "li":
                    mark = f"{number}. " if name == "ol" else BULLET
                    number += 1
                    # 入れ子は全角空白で字下げ
                    tokens.extend([SOFT, "　" * depth + mark])
                    for i, sub in enumerate(c for c in child.children
                                            if not (isinstance(c, str) and not c.strip())):
                        # 先頭の<p>や<div>で行頭記号だけが孤立するのを防ぐ
                        if i == 0 and isinstance(sub, Tag) and sub.name in ("p", "div"):
                            for s in sub.children:
                                walk(s, depth + 1, pre)
                        else:
                            walk(sub, depth + 1, pre)
                    tokens.append(SOFT)
                else:
                    walk(child, depth, pre)
        else:
            for child in node.children:
                walk(child, depth, pre or name == "pre")
        if name in BLOCK_TAGS:
            tokens.append(SOFT)

    for child in cell.children:
        walk(child)

    out = ""
    for token in tokens:
        if token == SOFT:
            out = out.rstrip(" ")
            if out and not out.endswith("\n"):
                out += "\n"
        else:
            out += token.replace(HARD, "\n")

    out = out.replace("\xa0", " ")
    return "\n".join(line.strip(" \t") for line in out.split("\n")).strip("\n")


def span(cell, attr):
    """
    ## `rowspan` / `colspan` の値を取得する

    | 引数 | 型 | 内容 |
    |---|---|---|
    | `cell` | `Tag` | セル |
    | `attr` | `str` | 属性名 |

    | 戻り値の型 | 内容 |
    |---|---|
    | `int` | 結合数(不正な値は`1`) |
    """
    try:
        return max(int(cell.get(attr, 1)), 0)
    except ValueError:
        return 1


def parse_table(table):
    """
    ## 結合セルを展開して2次元配列にする

    | 引数 | 型 | 内容 |
    |---|---|---|
    | `table` | `Tag` | `<table>` |

    | 戻り値 | 型 | 内容 |
    |---|---|---|
    | `rows` | `list[list[Cell]]` | 展開後の表 |
    | `thead_count` | `int` | `<thead>`内の行数 |
    """
    # 入れ子の表の行は含めない。順番はthead→本体→tfoot
    groups = {"thead": [], "tbody": [], "tfoot": []}
    loose = []
    for child in table.find_all(["thead", "tbody", "tfoot", "tr"], recursive=False):
        if child.name == "tr":
            loose.append(child)
        else:
            groups[child.name].append(child.find_all("tr", recursive=False))
    sections = groups["thead"] + ([loose] if loose else []) + groups["tbody"] + groups["tfoot"]

    grid = {}
    top = 0
    width = 0
    for trs in sections:
        for r, tr in enumerate(trs):
            col = 0
            for cell in tr.find_all(["td", "th"], recursive=False):
                while (top + r, col) in grid:
                    col += 1
                text = cell_text(cell)
                # rowspan="0"はセクションの最後まで。セクションは越えない
                rs = min(span(cell, "rowspan") or len(trs), len(trs) - r)
                cs = span(cell, "colspan") or 1
                for dr in range(rs):
                    for dc in range(cs):
                        origin = dr == 0 and dc == 0
                        grid[(top + r + dr, col + dc)] = Cell(text, origin, cell.name == "th", id(cell))
                col += cs
                width = max(width, col)
        top += len(trs)

    rows = [[grid.get((r, c), Cell()) for c in range(width)] for r in range(top)]
    return rows, sum(len(t) for t in groups["thead"])


def to_formula(text):
    """
    ## 改行を含む文字列を1行の数式に変換する

    | 引数 | 型 | 内容 |
    |---|---|---|
    | `text` | `str` | セルの文字列 |

    | 戻り値の型 | 内容 |
    |---|---|
    | `str` | `="a"&CHAR(10)&"b"`形式(改行がなければそのまま) |
    """
    if "\n" not in text:
        return text
    lines = []
    for line in text.split("\n"):
        # 長い行は分割して`&`で連結する
        chunks = [line[i:i + LITERAL_LIMIT]
                  for i in range(0, len(line), LITERAL_LIMIT)] or [""]
        lines.append("&".join('"' + c.replace('"', '""') + '"' for c in chunks))
    formula = "=" + "&CHAR(10)&".join(lines)
    if len(formula) > FORMULA_LIMIT:
        raise ValueError(f"数式が{FORMULA_LIMIT}文字を超えます。ONE_LINEをFalseにしてください")
    return formula


class HTML2CSV:
    """
    ## HTMLの表をCSVに変換するクラス

    | メンバ | 型 | 内容 |
    |---|---|---|
    | `names` | `list[str]` | 全列の名前(複数段の見出しは`_`で連結) |
    | `_rows` | `list[list[Cell]]` | データ行 |
    | `_merge` | `str` | 結合セルの扱い |
    | `_primary` | `int` or `None` | 主キーの列番号(0始まり) |
    | `_cols` | `list[int]` | 出力する列番号(0始まり) |
    """

    def __init__(self, html, table=1, header_rows=None, merge="fill", ONE_LINE = True):
        """
        ## HTMLを読み込んで表を解析する

        | 引数 | 型 | 内容 |
        |---|---|---|
        | `html` | `str` or `bytes` | HTMLの内容(ファイル名ではない) |
        | `table` | `int` | 何番目の表か(1始まり) |
        | `header_rows` | `int` or `None` | 見出し行数(`None`は自動判定) |
        | `merge` | `str` | `fill`=全マスに同じ値 / `first`=左上のみ |
        """
        self.ONE_LINE = ONE_LINE
        
        tables = BeautifulSoup(html, "html.parser").find_all("table")
        if not 1 <= table <= len(tables):
            raise ValueError(f"表{table}がありません(表の数: {len(tables)})")
        rows, thead_count = parse_table(tables[table - 1])

        if header_rows is None:
            header_rows = thead_count
            if not header_rows:
                while header_rows < len(rows) and all(c.is_th for c in rows[header_rows]):
                    header_rows += 1
                header_rows = header_rows if 0 < header_rows < len(rows) else 1

        self.names = []
        for c in range(len(rows[0]) if rows else 0):
            parts = []
            for row in rows[:header_rows]:
                text = row[c].text.replace("\n", " ")
                if text and text not in parts:
                    parts.append(text)
            self.names.append("_".join(parts) or f"列{c + 1}")

        self._rows = rows[header_rows:]
        self._merge = merge
        self._primary = None
        self._cols = list(range(len(self.names)))

    def _index(self, col):
        """
        ## 列の指定を列番号に変換する

        | 引数 | 型 | 内容 |
        |---|---|---|
        | `col` | `str` or `int` | 列名、または列番号(1始まり) |

        | 戻り値の型 | 内容 |
        |---|---|
        | `int` | 0始まりの列番号 |
        """
        if col in self.names:
            return self.names.index(col)
        if str(col).isdecimal() and 1 <= int(col) <= len(self.names):
            return int(col) - 1
        raise ValueError(f"列が見つかりません: {col}")

    def primary_col(self, col):
        """
        ## 主キー(基準となる列)を選択する

        | 引数 | 型 | 内容 |
        |---|---|---|
        | `col` | `str` or `int` | 列名、または列番号(1始まり) |

        | 戻り値の型 | 内容 |
        |---|---|
        | `HTML2CSV` | 自分自身 |
        """
        self._primary = self._index(col)
        return self

    def col_select(self, cols=()):
        """
        ## 出力する列と順番を選択する

        | 引数 | 型 | 内容 |
        |---|---|---|
        | `cols` | `list` | 列名か列番号の並び(空は全列) |

        | 戻り値の型 | 内容 |
        |---|---|
        | `HTML2CSV` | 自分自身 |
        """
        self._cols = [self._index(c) for c in cols] or list(range(len(self.names)))
        return self

    def _records(self):
        """
        ## 出力するレコードを作る

        主キーが同じ値の行は1レコードにまとめ、値を改行で連結する。
        主キーが空の行はまとめない。

        | 戻り値の型 | 内容 |
        |---|---|
        | `list[list[str]]` | 選択した列だけのレコード |
        """
        groups = {}
        for i, row in enumerate(self._rows):
            key = row[self._primary].text if self._primary is not None else ""
            groups.setdefault(key or i, []).append(row)

        records = []
        for rows in groups.values():
            record = []
            for c in self._cols:
                cells = [row[c] for row in rows]
                if c == self._primary or len({x.source for x in cells}) == 1:
                    # 主キーと、全行にまたがる結合セルは1回だけ出力
                    first = cells[0]
                    show = first.origin or self._merge == "fill" or c == self._primary
                    record.append(first.text if show else "")
                else:
                    # 同じ値でも、別のセルなら行の対応を保つために残す
                    record.append("\n".join(
                        x.text if x.origin or self._merge == "fill" else ""
                        for x in cells))
            records.append(record)
        return records

    def save(self, path):
        """
        ## CSVファイルに保存する

        | 引数 | 型 | 内容 |
        |---|---|---|
        | `path` | `str` or `Path` | 出力先 |

        | 戻り値の型 | 内容 |
        |---|---|
        | `int` | 出力したレコード数 |
        """
        records = self._records()
        over = sum(len(v) > EXCEL_LIMIT for r in records for v in r)
        if over:
            print(f"警告: {EXCEL_LIMIT}文字を超えるセルが{over}個あります", file=sys.stderr)
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
            writer.writerow([self.names[c] for c in self._cols])
            if self.ONE_LINE:
                writer.writerows([to_formula(v) for v in r] for r in records)
            else:
                writer.writerows(records)
        return len(records)


def main():
    """
    ## エントリーポイント

    | 引数 | 内容 | 省略時 |
    |---|---|---|
    | `sys.argv[1]` | 入力HTMLファイル | `DEFAULT_HTML` |
    | `sys.argv[2]` | 出力CSVファイル | `DEFAULT_CSV` |
    """
    
    # ## 出力設定
    #
    # | 定数名 | 内容 |
    # |---|---|
    # | `DEFAULT_HTML` | 引数がないときの入力ファイル |
    # | `DEFAULT_CSV` | 引数がないときの出力ファイル |
    # | `PRIMARY_COL` | 基準列(同じ値の行を1レコードにまとめる) |
    # | `COLUMNS` | 出力する列と順番 |
    # | `ONE_LINE` | `True`=改行を`CHAR(10)`の数式にして1レコード1行 / `False`=セル内改行のまま |
    DEFAULT_HTML = "tls_source.html"
    DEFAULT_CSV = "tls.csv"
    PRIMARY_COL = "バージョン"
    COLUMNS = ["バージョン", "規格", "変更点", "暗号スイート", "利用可能暗号形式"]
    
    args = sys.argv[1:]
    src = args[0] if len(args) > 0 else DEFAULT_HTML
    dst = args[1] if len(args) > 1 else DEFAULT_CSV

    conv = HTML2CSV(Path(src).read_bytes())
    conv.primary_col(PRIMARY_COL)
    conv.col_select(COLUMNS)
    print(f"出力しました: {dst}({conv.save(dst)}件)")


if __name__ == "__main__":
    main()
