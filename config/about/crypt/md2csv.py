"""
# md2csv.py

マークダウンの表を、Excel向けのCSVに変換する。

## 使い方

`python md2csv.py [入力.md [出力.csv]]`

## コマンドライン引数

| 引数 | 型 | 省略時の値 | 説明 |
|---|---|---|---|
| `入力.md` | `str` | `crypt_normalized.md` | 変換元のマークダウンファイル(UTF-8) |
| `出力.csv` | `str` | `crypt.csv` | 出力先(BOM付きUTF-8) |

省略時のファイルは、実行時のカレントディレクトリを基準にする。

## HTMLタグの変換規則

| 変換前 | 変換後 |
|---|---|
| `<br>` | セル内改行(LF = `CHAR(10)`) |
| `<li>` | 改行して行頭に `・` |
| `<ul>` `</ul>` | 改行 |
| `</li>` `<b>` `</b>` | 削除 |

## CSVへの出力規則

| 対象 | 出力 |
|---|---|
| セル内改行 | `="前"&CHAR(10)&"後"` の数式 |
| データ内の半角カンマ | セル内改行 |
| 改行もカンマもないセル | 文字列のまま |
"""
import csv
import re
import sys


def clean(cell: str) -> str:
    """
    ## clean

    セル内のHTMLタグを、改行と箇条書き記号に置き換える。

    | 区分 | 名前 | 型 | 説明 |
    |---|---|---|---|
    | 引数 | `cell` | `str` | 変換前のセル文字列 |
    | 戻り値 | - | `str` | 変換後のセル文字列 |
    """
    cell = re.sub(r"<br\s*/?>|</?ul>", "\n", cell)
    cell = cell.replace("<li>", "\n・")
    cell = re.sub(r"</li>|</?b>", "", cell)
    return re.sub(r"\n{2,}", "\n", cell).strip()


def to_formula(cell: str) -> str:
    """
    ## to_formula

    複数行のセルを、物理的な改行を含まないExcelの数式に変換する。

    | 区分 | 名前 | 型 | 説明 |
    |---|---|---|---|
    | 引数 | `cell` | `str` | 改行を含み得るセル文字列 |
    | 戻り値 | - | `str` | 数式、または元の文字列 |
    """
    cell = re.sub(r"\s*,\s*", "\n", cell)
    if "\n" not in cell:
        return cell
    parts = ['"' + p.replace('"', '""') + '"' for p in cell.split("\n")]
    return "=" + "&CHAR(10)&".join(parts)


def convert(src: str, dst: str) -> None:
    """
    ## convert

    全ての表を1つのCSVにまとめ、先頭に見出し名の列を追加する。

    | 区分 | 名前 | 型 | 説明 |
    |---|---|---|---|
    | 引数 | `src` | `str` | 入力ファイルのパス |
    | 引数 | `dst` | `str` | 出力ファイルのパス |
    | 戻り値 | - | `None` | なし |
    """
    rows, header, section = [], None, ""
    with open(src, encoding="utf-8-sig") as f:
        for line in map(str.strip, f):
            if line.startswith("#"):
                section = line.lstrip("#").strip()
            elif line.startswith("|") and not re.fullmatch(r"[|\-: ]+", line):
                cells = [clean(c) for c in line.strip("|").split("|")]
                if cells[0] == "名称":
                    header = header or ["大分類"] + cells
                else:
                    rows.append([section] + cells)
    assert all(len(r) == len(header) for r in rows), "列数が一致しない行があります"
    with open(dst, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([[to_formula(c) for c in r] for r in [header] + rows])


if __name__ == "__main__":
    args = sys.argv[1:]
    defaults = ["crypt_normalized.md", "crypt.csv"]
    convert(*(args + defaults[len(args):])[:2])
