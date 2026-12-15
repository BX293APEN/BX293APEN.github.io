#!/usr/bin/env python3
"""
# patch_jp.py

**概要**: xkb の `jp` 配列 (106) に、Sunshine 経由の入力で不足するキー定義を追加する。

## 引数

| 引数 | 内容 | 省略時 |
| --- | --- | --- |
| `argv[1]` | 対象ファイルのパス | `/usr/share/X11/xkb/symbols/jp` |

## 追加するキー定義

| マーカー | キー | 定義 (Level1, Level2, Level3, Level4) | 目的 |
| --- | --- | --- | --- |
| `// sunshine: ro key` | `<LSGT>` (`ろ`) | `\\`, `_`, `\\|`, `¥` | Sunshine 経由で `<LSGT>` として届く `ろ` キーの定義 |
| `// sunshine: shift0 bar` | `<AE10>` (`0`) | `0`, `\\|` | `Shift + 0` で縦棒 `\\|` を入力できるようにする |

## 動作

| 項目 | 内容 |
| --- | --- |
| 冪等 | マーカーごとに判定し、追加済みのものはスキップする |
| バックアップ | `<対象>.bak` を作る (既にあれば作らない) |
"""
import os
import shutil
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/X11/xkb/symbols/jp"

# 追加するブロック: (マーカー, 追加する行)
BLOCKS = [
    (
        "// sunshine: ro key",
        '    include "level3(ralt_switch)"\n'
        '    key <LSGT>\t{ type[group1]="FOUR_LEVEL", [ backslash, underscore, bar, yen ] };\n',
    ),
    (
        "// sunshine: shift0 bar",
        "    key <AE10>\t{ [ 0, bar ] };\n",
    ),
]

src = open(path, encoding="utf-8").read()

# 未追加のブロックだけを抽出する
todo = [(m, body) for m, body in BLOCKS if m not in src]
if not todo:
    print("既に追加済みです")
    sys.exit(0)

anchor = "    key <AE13>\t{[ backslash, bar\t]};\n"
if src.count(anchor) != 1:
    sys.exit("想定した行が見つかりません。手動で編集してください")

addition = "".join(f"\n    {m}\n{body}" for m, body in todo)

# バックアップは未作成の場合のみ
if not os.path.exists(path + ".bak"):
    shutil.copyfile(path, path + ".bak")

open(path, "w", encoding="utf-8").write(src.replace(anchor, anchor + addition))
print("追加しました:", path, "->", ", ".join(m for m, _ in todo))
