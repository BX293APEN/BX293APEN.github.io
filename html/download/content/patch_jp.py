#!/usr/bin/env python3
"""
# patch_jp.py

**概要**: xkb の `jp` 配列 (106) に、Sunshine 経由の入力で不足するキー定義を追加する。

## 使い方

```python
KeyBindChange().save()
KeyBindChange(keyPath="./jp").save()
```

コマンドラインからは `python3 patch_jp.py [対象ファイルのパス]` で実行できる。
"""
import os
import shutil
import sys

# ---------------------------------------------------------------------------
# 既定値
# ---------------------------------------------------------------------------

DEFAULT_KEY_PATH = "/usr/share/X11/xkb/symbols/jp"

"""
## DEFAULT_KEY_BIND

追加するキー定義の既定値。キー名をキーとする辞書。

| メンバ | 型 | 必須 | 内容 |
| --- | --- | --- | --- |
| `symbols` | `list[str]` | 必須 | 各レベルのシンボル (Level1, Level2, ...) |
| `type` | `str` | 任意 | `type[group1]` に指定するタイプ名 |
| `include` | `str` | 任意 | キー定義の直前に挿入する `include` の対象 |
| `marker` | `str` | 任意 | 冪等判定用のマーカー (省略時は `// sunshine: <キー名>`) |

| キー | 定義 (Level1, Level2, Level3, Level4) | 目的 |
| --- | --- | --- |
| `<LSGT>` (`ろ`) | `backslash`, `underscore`, `bar`, `yen` | Sunshine 経由で `<LSGT>` として届く `ろ` キーの定義 |
| `<AE10>` (`0`) | `0`, `bar` | `Shift + 0` で縦棒 `bar` を入力できるようにする |
"""
DEFAULT_KEY_BIND = {
    "<LSGT>": {
        "marker": "// sunshine: ro key",
        "include": "level3(ralt_switch)",
        "type": "FOUR_LEVEL",
        "symbols": ["backslash", "underscore", "bar", "yen"],
    },
    "<AE10>": {
        "marker": "// sunshine: shift0 bar",
        "symbols": ["0", "bar"],
    },
}

# 追加位置の目印となる行 (ファイル内にちょうど 1 つ存在すること)
ANCHOR = "    key <AE13>\t{[ backslash, bar\t]};\n"


class KeyBindChange:
    """
    # KeyBindChange

    **概要**: xkb のシンボルファイルへキー定義を追記するクラス。

    ## 動作

    | 項目 | 内容 |
    | --- | --- |
    | 冪等 | マーカーごとに判定し、追加済みのものはスキップする |
    | バックアップ | `<対象>.bak` を作る (既にあれば作らない) |
    | 追加位置 | `ANCHOR` で指定した行の直後 |
    """

    def __init__(self, keyPath=DEFAULT_KEY_PATH, keyBind=None):
        """
        ## `__init__`

        ### 引数

        | 引数 | 型 | 内容 | 省略時 |
        | --- | --- | --- | --- |
        | `keyPath` | `str` | 対象ファイルのパス | `/usr/share/X11/xkb/symbols/jp` |
        | `keyBind` | `dict` | 追加するキー定義 (`DEFAULT_KEY_BIND` と同じ形式) | `DEFAULT_KEY_BIND` |
        """
        self.keyPath = keyPath
        self.keyBind = DEFAULT_KEY_BIND if keyBind is None else keyBind

    def _marker(self, key, define):
        """
        ## `_marker`

        **概要**: 冪等判定に使うマーカー文字列を返す。

        ### 引数

        | 引数 | 型 | 内容 |
        | --- | --- | --- |
        | `key` | `str` | キー名 (例: `<LSGT>`) |
        | `define` | `dict` | キー定義 |

        ### 戻り値

        | 型 | 内容 |
        | --- | --- |
        | `str` | `define["marker"]`、無ければ `// sunshine: <キー名>` |
        """
        return define.get("marker", f"// sunshine: {key}")

    def _body(self, key, define):
        """
        ## `_body`

        **概要**: 1 キー分の追加行 (`include` 行 + `key` 行) を組み立てる。

        ### 引数

        | 引数 | 型 | 内容 |
        | --- | --- | --- |
        | `key` | `str` | キー名 (例: `<LSGT>`) |
        | `define` | `dict` | キー定義 |

        ### 戻り値

        | 型 | 内容 |
        | --- | --- |
        | `str` | 末尾が改行の、追加するテキスト |
        """
        body = ""
        if "include" in define:
            body += f'    include "{define["include"]}"\n'

        symbols = "[ " + ", ".join(define["symbols"]) + " ]"
        if "type" in define:
            symbols = f'type[group1]="{define["type"]}", {symbols}'

        body += f"    key {key}\t{{ {symbols} }};\n"
        return body

    def save(self):
        """
        ## `save`

        **概要**: 未追加のキー定義を対象ファイルへ書き込む。

        ### 戻り値

        | 型 | 内容 |
        | --- | --- |
        | `list[str]` | 今回追加したキー名のリスト (全て追加済みなら空) |

        ### 例外

        | 例外 | 発生条件 |
        | --- | --- |
        | `RuntimeError` | `ANCHOR` の行が 1 つに特定できない |
        """
        with open(self.keyPath, encoding="utf-8") as f:
            src = f.read()

        # 未追加のキー定義だけを抽出する
        todo = [
            (key, self._marker(key, define), self._body(key, define))
            for key, define in self.keyBind.items()
            if self._marker(key, define) not in src
        ]
        if not todo:
            return []

        if src.count(ANCHOR) != 1:
            raise RuntimeError("想定した行が見つかりません。手動で編集してください")

        addition = "".join(f"\n    {marker}\n{body}" for _, marker, body in todo)

        # バックアップは未作成の場合のみ
        if not os.path.exists(self.keyPath + ".bak"):
            shutil.copyfile(self.keyPath, self.keyPath + ".bak")

        with open(self.keyPath, "w", encoding="utf-8") as f:
            f.write(src.replace(ANCHOR, ANCHOR + addition))

        return [key for key, _, _ in todo]


def main():
    """
    ## `main`

    **概要**: コマンドライン実行用のエントリポイント。

    ### 引数 (コマンドライン)

    | 引数 | 内容 | 省略時 |
    | --- | --- | --- |
    | `argv[1]` | 対象ファイルのパス | `/usr/share/X11/xkb/symbols/jp` |
    """
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_KEY_PATH

    try:
        added = KeyBindChange(keyPath=path).save()
    except RuntimeError as e:
        sys.exit(str(e))

    if added:
        print("追加しました:", path, "->", ", ".join(added))
    else:
        print("既に追加済みです")


if __name__ == "__main__":
    main()
