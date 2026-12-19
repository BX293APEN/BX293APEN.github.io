import re, html, os, sys


# ## 確認用ページのひな形
#
# | プレースホルダ | 置換先 |
# |---|---|
# | `__TITLE__` | `<title>` に入るページのタイトル(最初の `#` の見出し。なければ ID) + `(確認用)` |
# | `__CSS__` | CSS のファイル名 |
# | `__JS__` | JavaScript のファイル名 |
# | `__FRAGMENT__` | `build` の結果(HTML の断片) |
# | `__HIGHLIGHT__` | `set_code_lang` を呼んだときだけ、highlight.js(CDN)と、その言語定義・テーマ・起動の記述が入る。呼ばなければ空 |
PREVIEW = r"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__(確認用)</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<link href="__CSS__" rel="stylesheet">
__HIGHLIGHT__
<script>
// 確認用: 計算式(TeX)を MathJax で描画する(本番ページ側の仕組みがある場合は不要)
window.MathJax = { tex: { inlineMath: [], displayMath: [['\\\\[', '\\\\]']] } };
</script>
<script src="https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-chtml.js" async></script>
</head>
<body class="container-fluid">
__FRAGMENT__
<script>
// 確認用: 本番ページが持つ createTableSearch の代わりの簡易版(タグ・キーワードの絞り込みだけ)
if (typeof createTableSearch === 'undefined') {
    window.createTableSearch = (o) => {
        const app = document.getElementById(o.appId), q = document.getElementById(o.inputId);
        const cnt = document.getElementById(o.countId), clr = document.getElementById(o.clearId);
        const rows = [...app.querySelectorAll(o.rowSelector)];
        const sel = new Set();
        const norm = (s) => s.normalize('NFKC').toLowerCase();
        const run = () => {
            const words = norm(q.value).split(/\\s+/).filter(Boolean);
            let n = 0;
            rows.forEach((r) => {
                const tags = r.getAttribute(o.rowTagsAttr).split('|');
                const ok = [...sel].every((t) => tags.includes(t)) && words.every((w) => norm(r.textContent).includes(w));
                r.hidden = !ok; if (ok) n++;
            });
            app.querySelectorAll('[' + o.tagAttr + ']').forEach((b) => b.classList.toggle('active', sel.has(b.getAttribute(o.tagAttr))));
            cnt.textContent = n + ' / ' + rows.length + ' 件';
        };
        app.addEventListener('click', (e) => {
            const b = e.target.closest('[' + o.tagAttr + ']');
            if (!b) return;
            const t = b.getAttribute(o.tagAttr);
            sel.has(t) ? sel.delete(t) : sel.add(t);
            run();
        });
        q.addEventListener('input', run);
        clr.addEventListener('click', () => { sel.clear(); q.value = ''; run(); });
        run();
    };
}
</script>
<script src="__JS__"></script>
</body>
</html>
"""


class RefRow(list):
    """
    ## 列構成の違う表(型の一覧・優先順位の表など)を、1行にまとめたもの

    `list`(列数ぶんのセル)として扱えるが、1列目は見出しの名前で、残りは空。
    `html` に、見出しの下の内容(表・説明文)を HTML にしたものを持つ。`row_html` が、1列目以外を結合した1つのセルにして出す。
    """
    html = ""


class TableMD2HTML:
    r"""
    ## Markdown の表を、タグ検索付きの Bootstrap 用 HTML・CSS・JavaScript に変換するクラス

    `bookkeeping` 用の `BookkeepingMD2HTML` を一般化したもの。
    表の列は `get_column` で設定し、ID・クラス名は Markdown の `#`(最初の1つ)から決める。

    | メソッド | 役割 |
    |---|---|
    | `__init__` | パスの解決・テンプレートの読み込み・ID の決定 |
    | `find_src` | `src` を省略したとき、スクリプトのフォルダから Markdown を1つ探す |
    | `get_column` | Markdown の表に必要な列(列名のリスト)を設定する |
    | `set_listbox` | リストボックスに入れたい列(列名のリスト)を設定する |
    | `find_title` | Markdown の最初の `#` の見出しを探す |
    | `make_id` | 見出しの文字列から、ID に使える文字列を作る |
    | `plain` | HTML タグを除いた検索用の文字列にする |
    | `split_cells` | 表の1行を、セルのリストに分ける(`\|` は区切りにしない) |
    | `parse` | Markdown を、見出しの経路つきの行データに変換する |
    | `mark_term` | 1列目の先頭の印(`#`)を外し、その用語をタグ(用語タグ)として登録する |
    | `class_tree` | 見出しと用語タグの経路から、分類の木(入れ子)を作り、タグ名の衝突を調べる |
    | `tags_of` | 行ごとにタグを決める(見出しの経路 + 自身の用語タグ + `タグ` 列) |
    | `check_clean` | 残っていてはいけない文字列(`clean_ng`)がないか確認する |
    | `check_tags` | 特徴タグが、他の列の内容と食い違っていないか確認する(食い違いは警告) |
    | `md_inline` | セル内の Markdown(`**…**`・`` `…` ``・```` ```…``` ````)を HTML にする。HTML で書かれた `<pre>`・`<code>` はそのまま残す |
    | `add_note` | 見出しの下(例: `## 型表記`)を、表の行にせず、HTML テンプレートのプレースホルダ(例: `__TYPES__`)に注釈として入れる設定。`show_title=False` で見出しの名前を出さない |
    | `set_code_lang` | コードブロックを `<pre><code class="language-xxx">` にする設定(highlight.js 用)。`<pre>` 内の `<br>` は改行にする |
    | `code_blocks` | HTML 内の `<pre><code>` に、`class="language-xxx"` を付ける(`build` が呼ぶ) |
    | `merge_same` | 1列目が同じ名前の続く行を、先頭の列(例: 関数など・説明)だけセル結合する設定 |
    | `merge_ditto` | 指定した列(例: 使用例)で、セルが `〃` の行を、上の行のセルとセル結合する設定 |
    | `ditto_cols` | `merge_ditto` で指定した列の名前を、表に出す列の中での位置にする |
    | `allow_other_tables` | 列構成の違う表(型の一覧・優先順位など)を、エラーにせず、見出しごとに1行にまとめる設定 |
    | `blocks_html` / `table_html` / `note_html` | 注釈・まとめた行に使う、Markdown(文・表・箇条書き・コードブロック)から HTML への変換 |
    | `groups_of` | セル結合する行(同じ名前の続く行・`〃` の行)を見つけ、行ごと・列ごとの指示を返す |
    | `add_element` | 表のセルにネストして入れ込む HTML を、後から追加する |
    | `load_fragments` | 追加された断片(ファイル・文字列)を、差し込みの1件ずつに分ける |
    | `inject` | 断片を、指示された行・列のセルにネストして入れ込む |
    | `listbox_of` | 行ごとに、リストボックスに入れる項目(`-` と空は除く)を取り出す |
    | `listbox_html` | 上部のリストボックス(`<select>`)を作る |
    | `row_html` | 1行分の `<tr>` を作る |
    | `group` | 上部のタグボタン群(特徴)を作る |
    | `class_group` | 上部の分類ボタン群を、木の形(入れ子・インデント)にして作る |
    | `build` | HTML 全体を組み立てて文字列で返す |
    | `save_html` | HTML の断片を書き出す |
    | `save_css` | CSS を書き出す |
    | `save_js` | JavaScript を書き出す |
    | `save` | 上の3つをまとめて書き出す |
    | `save_preview` | 単体で開ける確認用ページを書き出す(任意。数式も描画する) |

    ## Markdown に書くもの

    HTML に取り込むのは、**見出しと Markdown の表だけ**。それ以外(箇条書き・説明文・コードブロックなど)は無視する。
    ただし、`add_note` で指定した見出しの下と、`allow_other_tables` で1行にまとめた表の見出しの下は、説明文・箇条書き・コードブロックも HTML にする。

    | 要素 | 書き方 | 変換後 |
    |---|---|---|
    | `# 名前` | 最初の1つが、プロジェクト名。ID・クラス名のもとになる | 下の「ID の決まり」を参照。それ以外の `#` は、見出しの経路を空にするだけ |
    | `## 大分類` | 大分類の見出し | 分類タグ(大分類)になる |
    | `### 分類` 以降 | `#` の数だけ深くなる(`#####` や `############` も可) | 分類タグになる(木の中で、1つ上の分類の下に入る) |
    | `#用語` | 1列目の先頭に `#` を付けた行(例: `#現金出納帳`) | その用語が、見出しと同じようにタグ(用語タグ)になる |
    | 表 | `get_column` で設定した列。1行目(見出し行)は列名と一致していなければエラー。区切り行(`\| --- \|`)は読み飛ばす | 1つの表にまとめる |
    | `` `コード` `` | セル内のバッククォート | `<code>コード</code>`(中身は HTML エスケープ) |
    | `**強調**` | セル内の強調(コードを囲んでもよい) | `<strong>強調</strong>` |
    | ```` ```言語<br>行1<br>行2``` ```` | セル内のコードブロック(改行は `<br>`。1行だけなら行内のコード) | `<pre><code>…</code></pre>` |
    | `<pre><code>…</code></pre>` | HTML で書かれたコードブロック(中の `` ` `` や `**` は変換しない。`<`・`&` は `&lt;`・`&amp;` で書く) | そのまま(`set_code_lang` を呼んだときは、`class` の追加と `<br>` の改行化だけ行う) |
    | `## 型表記` など(`add_note`) | 見出しの下の説明文・表・箇条書き・コードブロックは、注釈として HTML にする | 表の行・タグにはならない。テンプレートの `__プレースホルダ__` に入る。見出しの名前は、既定では太字で先頭に付く(`show_title=False` で付けない) |
    | 列構成の違う表(`allow_other_tables`) | その見出しの下の内容を、全列を結合した1行にする | 見出しの名前が1列目に出る。見出しの分類タグで絞り込める |
    | `〃`(`merge_ditto`) | `merge_ditto` で指定した列のセルに、`〃` だけを書く | 上の行のセル(`〃` でない、いちばん近い行)と結合して1つのセルになる。上の行と Markdown の行が連続し、見出しの経路も同じでなければエラー |

    ## リストボックスの決まり

    `set_listbox` で渡した列は、表には出さず、上部の1つのリストボックス(`<select>`)の項目になる(`タグ` 列と同じ扱い)。
    選ぶと、その項目を持つ行だけに絞り込む(選べるのは1つだけ。先頭の「指定なし」で解除)。

    | 決まり | 内容 |
    |---|---|
    | 項目にするもの | 列のセルの文字列(`` `…` ``・`**…**` は外した表示用の文字列) |
    | 項目にしないもの | セルが `-` または空の行(その行は、その列では何も追加しない) |
    | 項目の並び | 記号 → アルファベット(大文字・小文字は区別しない)→ 日本語の順。複数の列を渡したときも、1つのリストボックスにまとめる |
    | 同じ文字列 | 1つの項目にまとめる(同じ文字列の行は、すべて絞り込みに残る) |
    | 行・タグとの関係 | 項目の文字列は、行の `data-tags` にだけ加わる(行のバッジ・上部のタグボタンには出さない) |
    | 名前の重複 | 特徴のタグ名と同じ文字列、または `\|` を含む文字列はエラー。見出し・用語タグ(`Err` など)と同じ文字列は許可する(選ぶと、そのタグで絞り込む。下の「用語タグとの関係」) |
    | 用語タグとの関係 | メソッドのある行は、項目にオブジェクト名(`Err` `Range` など。1列目の名前)を書く。選ぶと、そのオブジェクトの行(メソッド・プロパティ)がすべて残る。`If` `Dim` などメソッドのない行は、これまでどおり構文の名前を書く |
    | 列の条件 | 1列目と `タグ` 列は指定できない。同じ列を2回は渡せない |
    | 表ごとの違い | 渡した列は、表ごとにあってもなくてもよい(ない表の行は、その列が空として扱われ、項目に入らない)。並びも表ごとに自由 |
    | `get_column` にない列 | 渡してもエラーにしない。表にあれば読む。どの表にもなければ、`build` が警告する(列名の誤字の検出) |

    ## ID の決まり

    | 項目 | 内容 |
    |---|---|
    | 元になる文字列 | 引数 `app_id`。なければ最初の `#` の見出し。それもなければ(または英数字・`-`・`_` が1つもなければ)入力ファイルの名前(拡張子なし) |
    | 使える文字 | 英数字・`-`・`_`。それ以外の連続は `-` に置き換える。先頭が数字なら `p` を付ける |
    | 例 | `# projectA` なら `projectA` |

    | プレースホルダ | 置換先 | 使う場所 |
    |---|---|---|
    | `__ID__` | ID(例: `projectA`) | HTML・CSS・JavaScript のテンプレート。`#__ID__-app` `__ID__-q` `.__ID__-nested` など |
    | `__TITLE__` | 最初の `#` の見出し(なければ ID)。HTML エスケープ済み | HTML テンプレートの先頭の見出し(`<h2>`) |
    | `__NAME__` | 1列目の列名 | HTML テンプレートの見出し行 |
    | `__HEAD__` | 2列目以降(`タグ` 列を除く)の `<th>` の並び | HTML テンプレートの見出し行 |
    | `__LISTBOX__` | 上部のリストボックス(`set_listbox` を呼ばなければ空) | HTML テンプレート |
    | `__FILTERS__` | 上部のタグボタン群 | HTML テンプレート |
    | `__ROWS__` | 表の行(`<tr>` の並び) | HTML テンプレート |
    | `__TYPES__` など(`add_note` で決めた名前) | 注釈の見出しの下を HTML にしたもの(見出しの名前の太字は、`show_title=False` なら付かない) | HTML テンプレート(注釈を出したい場所) |

    置換は1回で行うので、Markdown の中に `__ROWS__` などの文字列があっても、置き換えられない。

    ## タグの決まり

    | 系統 | 内容 |
    |---|---|
    | 分類 | 見出しの経路(`大分類 > 分類 > 小分類 …`)の全要素 + 自分が用語タグならその名前 + `タグ` 列に書いた見出し名(経路の全要素が加わる)・用語タグ(その用語の所属する分類と用語名が加わる)。上の階層を選ぶと、その下の行もすべて残る |
    | 特徴 | `タグ` 列に書いた特徴タグ(`features` で渡したもの。なければ特徴タグはなし) |

    表のない見出しも、タグにする(件数は `0`)。`タグ` 列には、次のいずれかだけを書く。

    | 書くもの | 使いどころ |
    |---|---|
    | 見出しの名前(`#` を除く、どの階層の見出しでもよい) | 同じ行が別の見出しの下にも属するとき。経路の上の階層も付く(例: `足し算` なら `四則演算` と `足し算`、`四則演算` なら `四則演算` だけ) |
    | 用語タグ(`#` を付けた用語の名前) | 別の分類にある用語へ関連づけるとき。その用語の所属する分類も付く |
    | 特徴タグ(`features`) | 見出しからは決まらない性質 |

    | 決まり | 内容 |
    |---|---|
    | 名前の重複 | 同じ名前を、別の見出しの下(別の大分類を含む)・特徴のタグ名・見出しと用語タグの間で重ねるとエラー |
    | 未定義のタグ | `タグ` 列に、見出し・用語タグ・特徴のどれにもない名前があるとエラー(誤字の検出) |
    | 見出しの飛ばし | `##` の次が `####` など、1つ上の階層がない見出しはエラー |
    | 用語タグの名前 | `#` の次から、最初の `<br>` または `(` の前まで。同じ名前を2行に付けるとエラー |
    | 用語タグの遡り | `タグ` 列に書いた用語タグには、その用語の分類が付く。大分類は付かない(`TERM_UP_TOP`) |
    | 表が見出しの外 | `##` より前に表があるとエラー |
    | 列の不一致 | 表の1行目が `get_column` の列名と違う、または行のセルの数が違うとエラー |

    ## 断片 HTML の書式

    断片ファイルに、差し込み指示コメント `<!-- into: 1列目の値; col: 列名; at: 位置 -->` を書くと、
    次の指示コメントまで(またはファイル末尾まで)の HTML が、指示した行のセルにネストして入る。
    1つのファイルに、指示コメントを何個でも書ける。断片は `add_element` で後から追加する(追加しなければ、何も入れ込まない)。

    | キー | 必須 | 既定値 | 内容 |
    |---|---|---|---|
    | `into` | 必須 | (なし) | 差し込み先の行の1列目(完全一致)。0件・2件以上にマッチするとエラー |
    | `col` | 任意 | 2列目(`タグ` 列を除く) | 差し込み先の列名。1列目と `タグ` 列は指定できない |
    | `at` | 任意 | `end` | セル内の位置。`end`(既存の内容の後ろ)か `start`(前) |

    | 決まり | 内容 |
    |---|---|
    | 区切り | キーは `;` で区切る(`:` の左がキー、右が値) |
    | 包み方 | 差し込む HTML は `<div class="__ID__-nested">…</div>` で包まれる(CSS が、入れ子の表の見た目を整える) |
    | 先頭の内容 | 最初の指示コメントより前には、通常のコメント以外を書けない(書き忘れの検出) |
    | 空の断片 | 指示コメントの後ろに HTML がないとエラー |
    """

    # ## ファイル名・タグ列・断片の設定
    #
    # | 定数 | 値 | 内容 |
    # |---|---|---|
    # | `CSS_SUFFIX` | `"-style.css"` | 出力する CSS のファイル名の末尾(先頭は出力 HTML の名前) |
    # | `JS_SUFFIX` | `"-script.js"` | 出力する JavaScript のファイル名の末尾 |
    # | `TAG_COL` | `"タグ"` | タグを書く列の名前。`get_column` に1つだけ含め、1列目にはしない |
    # | `FRAG_DIRECTIVE` | 正規表現 | 差し込み指示コメント(`<!-- into: … -->`) |
    # | `FRAG_AT` | `("end", "start")` | 差し込む位置(既存の内容の後ろ・前) |
    # | `CLASS_SEP` | `" > "` | 経路の表示用の区切り(エラーメッセージ用) |
    #
    # 差し込む HTML を包む `<div>` のクラス名は `self.frag_class`(`{ID}-nested`)。
    CSS_SUFFIX = "-style.css"
    JS_SUFFIX = "-script.js"
    TAG_COL = "タグ"
    FRAG_DIRECTIVE = re.compile(r"<!--\s*into\s*:(.+?)-->", re.S)
    FRAG_AT = ("end", "start")
    CLASS_SEP = " > "

    # ## 見出しと用語タグの設定
    #
    # | 定数 | 値 | 内容 |
    # |---|---|---|
    # | `HEAD` | 正規表現 | Markdown の見出し行。`#` の数に上限はない(`##` が大分類、`###` 以降が分類・小分類…) |
    # | `FENCE` | 正規表現 | コードブロックの開始・終了の行(```` ``` ```` または `~~~`)。この間は見出し・表として読まない |
    # | `SEPARATOR` | 正規表現 | 表の区切り行(`\| --- \|`)。列数が合っていなくても読み飛ばす |
    # | `TERM_MARK` | `"#"` | 1列目の先頭に付けると、その用語がタグ(用語タグ)になる印。例: `#現金出納帳` |
    # | `TERM_END` | 正規表現 | 用語タグ名の終わり。印の次から、最初の `<br>` または `(` `（` の前までが名前 |
    # | `TERM_UP_TOP` | `False` | `タグ` 列に用語タグを書いた行に、その用語の大分類も付けるか。`False` なら付けない |
    HEAD = re.compile(r"(#+)\s+(.+?)\s*$")
    FENCE = re.compile(r"\s*(```|~~~)")
    SEPARATOR = re.compile(r"\|[\s:|-]*-[\s:|-]*$")
    TERM_MARK = "#"
    TERM_END = re.compile(r"<br\s*/?>|[(（]")
    TERM_UP_TOP = False

    def __init__(
        self,
        src=None,
        out=None,
        template="template/template.html",
        css_template="template/template.css",
        js_template="template/template.js",
        fragments=(),
        app_id=None,
        columns=None,
        listbox=None,
        features=(),
        feature_check=None,
        clean_ng=None,
    ):
        r"""
        ## 初期化

        相対パスは、このスクリプトのあるフォルダを基準に解決する。
        `columns` を渡さないときは、`build` の前に `get_column` を呼ぶこと。

        | 引数 | 型 | 既定値 | 説明 |
        |---|---|---|---|
        | `src` | `str` または `None` | `None` | 入力 Markdown。`None` なら、このスクリプトのあるフォルダの `.md` を自動で読み込む(`find_src`。1つだけある前提) |
        | `out` | `str` または `None` | `src` の拡張子を `.html` にしたもの | 出力 HTML |
        | `template` | `str` | `"template/template.html"` | HTML テンプレート |
        | `css_template` | `str` | `"template/template.css"` | CSS の元ファイル |
        | `js_template` | `str` | `"template/template.js"` | JavaScript の元ファイル |
        | `fragments` | `tuple[str, ...]` | `()` | 断片ファイルを最初から渡す場合に使う。後から入れるなら `add_element` を使う |
        | `app_id` | `str` または `None` | `None` | ID。`None` なら最初の `#` の見出しから決める(クラスの説明の「ID の決まり」を参照) |
        | `columns` | `list[str]` または `None` | `None` | 表の列名のリスト。渡すと `get_column` を呼ぶ |
        | `listbox` | `list[str]` または `None` | `None` | リストボックスに入れる列名のリスト。渡すと `set_listbox` を呼ぶ(`columns` も必要) |
        | `features` | `tuple[str, ...]` | `()` | `タグ` 列に書ける特徴タグ名。上部のボタン・行のタグは、この順に並ぶ |
        | `feature_check` | `dict` または `None` | `None` | 特徴タグの確認規則(`check_tags` を参照) |
        | `clean_ng` | `str` または `None` | `None` | 残っていてはいけない文字列の正規表現(`check_clean` を参照。注釈・まとめた表の行にも適用する)。`None` なら確認しない |
        """
        self.here = os.path.dirname(os.path.abspath(__file__))
        self.src = self._path(src) if src else self.find_src()
        self.out = self._path(out) if out else f"{os.path.splitext(self.src)[0]}.html"
        self.template = self._read(template)
        self.css_text = self._read(css_template)
        self.js_text = self._read(js_template)
        self.fragments = [self._path(p) for p in fragments]
        self.extra = []           # `add_element` で文字列として追加された断片(`load_fragments` が読む)
        stem = os.path.splitext(os.path.basename(self.out))[0]
        out_dir = os.path.dirname(self.out)
        self.out_css = os.path.join(out_dir, stem + self.CSS_SUFFIX)
        self.out_js = os.path.join(out_dir, stem + self.JS_SUFFIX)
        self.title = self.find_title()
        self.app_id = self.make_id(app_id or self.title, os.path.splitext(os.path.basename(self.src))[0])
        self.frag_class = f"{self.app_id}-nested"
        self.groups = ("分類", "特徴")
        self.feature = tuple(features)
        self.feature_check = dict(feature_check or {})
        self.clean_ng = re.compile(clean_ng) if clean_ng else None
        self.columns, self.tag_idx, self.body_cols = [], -1, []
        self.base_cols = []       # `get_column` で渡した列名(`set_listbox` が足した列を含まない)
        self.listbox_seen = set() # 表の見出し行に実際にあったリストボックスの列名(`parse` が設定)
        self.listbox_cols = []    # リストボックスに入れる列名(`set_listbox` が設定)
        self.listbox_idx = []     # `listbox_cols` の添字(`set_listbox` が設定)
        self.rows = 0
        self.heads = []           # 見出しと用語タグの経路(表のない見出しも含む)の出現順のリスト(`parse` が設定)
        self.head_names = set()   # 見出しの名前(用語タグを除く)(`parse` が設定)
        self.terms = {}           # 用語タグ名 → 宣言した行番号(`parse` が設定)
        self.own = {}             # 用語タグを宣言した行の行番号 → 用語タグ名(`parse` が設定)
        self.path_of = {}         # タグ名(見出し・用語タグ) → 大分類からの経路(`class_tree` が設定)
        self.warnings = []        # 警告のリスト(`build` が設定。`save_html` が表示)
        self.nested = 0           # セルに入れ込んだ断片の数(`inject` が設定)
        self.notes = {}           # 注釈にする見出しの名前 → プレースホルダ名(`add_note` が設定)
        self.code_lang = None     # コードブロック(`<pre><code>`)に付ける言語名(`set_code_lang` が設定。`None` なら `class` を付けない)
        self.note_show = {}       # 注釈にする見出しの名前 → 見出しの名前(タイトル)を表示するか(`add_note` が設定)
        self.note_lines = {}      # 注釈にする見出しの名前 → その見出しの下の行(`parse` が設定)
        self.merge = 0            # 先頭から何列を、同じ名前の行でセル結合するか(`merge_same` が設定。0なら結合しない)
        self.ditto = "〃"         # 結合した行の「同上」の印(`merge_same` が設定。`merge_ditto` も同じ印を使う)
        self.ditto_names = []     # `〃` で結合する列の名前(`merge_ditto` が設定。`get_column` で空に戻る)
        self.other_tables = False # 列構成の違う表を、エラーにせず1行にまとめるか(`allow_other_tables` が設定)
        self.prev = PREVIEW        # 確認用ページのひな形(ファイル先頭の `PREVIEW`)
        if columns is not None:
            self.get_column(columns)
        if listbox:
            self.set_listbox(listbox)   # `columns` がないときは、ここでエラーになる

    def _path(self, p):
        """
        ## 相対パスをスクリプト基準の絶対パスにする

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `p` | `str` | パス |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | パス | `str` | 絶対パス(絶対パスで渡されたらそのまま) |
        """
        return p if os.path.isabs(p) else os.path.join(self.here, p)

    def _read(self, p):
        """
        ## ファイルを UTF-8 で読み込む(改行コードはそのまま)

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `p` | `str` | パス(相対パスはスクリプト基準) |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 文字列 | `str` | ファイルの内容 |
        """
        with open(self._path(p), encoding="utf-8", newline="") as f:  # 改行コードを変換しない
            return f.read()

    @staticmethod
    def _write(path, text):
        """
        ## ファイルを UTF-8 で書き出す(改行コードはそのまま)

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `path` | `str` | 出力先パス |
        | `text` | `str` | 書き出す内容 |
        """
        with open(path, "w", encoding="utf-8", newline="") as f:  # 改行コードを変換しない
            f.write(text)

    def find_src(self):
        """
        ## このスクリプトのあるフォルダから、Markdown を1つ探す

        直下の `.md` だけを探す(`template/` などの中は探さない。拡張子の大文字・小文字は区別しない)。

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | パス | `str` | 見つかった `.md` の絶対パス |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `.md` が0個、または2個以上ある(2個以上のときは、一覧を示す) |
        """
        found = sorted(f for f in os.listdir(self.here)
                       if f.lower().endswith(".md") and os.path.isfile(os.path.join(self.here, f)))
        if len(found) != 1:
            raise ValueError(
                f"{self.here} に .md が {len(found)} 個あります(1個だけにしてください): {found}"
                if found else f"{self.here} に .md がありません")
        return os.path.join(self.here, found[0])

    def add_element(self, file=None, *, into=None, html=None, col=None, at="end"):
        """
        ## 表のセルにネストして入れ込む HTML を、後から追加する

        `build` の前なら、何回でも呼べる。追加した順に入れ込む。次の2通りの使い方がある(両方は指定できない)。

        | 使い方 | 指定するもの | 内容 |
        |---|---|---|
        | 断片ファイル | `file` | 差し込み指示コメント(`<!-- into: … -->`)を書いたファイル(例: `FS.html`)。1つのファイルに何個でも書ける |
        | HTML の文字列 | `into` と `html`(`col` `at` は任意) | 指示コメントなしで、1件だけ直接入れ込む |

        | 引数 | 型 | 既定値 | 説明 |
        |---|---|---|---|
        | `file` | `str` または `None` | `None` | 断片ファイルのパス(相対パスはスクリプト基準) |
        | `into` | `str` または `None` | `None` | 差し込み先の行の1列目(完全一致) |
        | `html` | `str` または `None` | `None` | 入れ込む HTML |
        | `col` | `str` または `None` | `None` | 差し込み先の列名。`None` なら2列目(`タグ` 列を除く) |
        | `at` | `str` | `"end"` | セル内の位置。`end`(既存の内容の後ろ)か `start`(前) |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 自分自身 | `TableMD2HTML` | `conv.add_element(…).add_element(…)` のように続けて呼べる |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `file` と `into`/`html` の両方、またはどちらもない。`html` が空。`at` が不正 |
        | `ValueError` | `file` のファイルがない |

        `col` の確認と、`into` にマッチする行の確認は、`build` のときに行う(列は `get_column` で決まるため)。
        """
        if (file is None) == (html is None and into is None):
            raise ValueError("add_element: file か、into と html のどちらか一方だけを指定してください")
        if file is not None:
            if into is not None or html is not None or col is not None:
                raise ValueError("add_element: file と一緒に into / html / col は指定できません")
            path = self._path(file)
            if not os.path.isfile(path):
                raise ValueError(f"add_element: ファイルがありません: {path}")
            self.fragments.append(path)
            return self
        if not into or not (html or "").strip():
            raise ValueError("add_element: into と html の両方が必要です(空にはできません)")
        if at not in self.FRAG_AT:
            raise ValueError(f"add_element: at {at!r} は使えません({', '.join(self.FRAG_AT)})")
        self.extra.append({"term": into, "col": col, "at": at, "html": html.strip(),
                           "where": f"add_element {len(self.extra) + 1}件目"})
        return self

    def get_column(self, columns):
        """
        ## Markdown の表に必要な列を設定する

        列名のリストを渡す。表の1行目(見出し行)は、このリストと一致していなければならない(`parse` が確認する)。
        `build` の前に必ず呼ぶ。

        | 位置 | 役割 |
        |---|---|
        | 1列目 | 名前の列。左に固定する。先頭に `#` を付けると用語タグになる(`mark_term`) |
        | `TAG_COL`(`タグ`)の列 | タグを書く列。表には出さず、バッジと上部のボタンになる |
        | それ以外 | 通常の列。そのまま表の列になる |

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `columns` | `list[str]` | 列名のリスト。例: `["API", "引数", "戻り値", "説明", "タグ"]` |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 列名のリスト | `list[str]` | 設定した列名(コピー) |

        | 設定する属性 | 型 | 説明 |
        |---|---|---|
        | `self.columns` | `list[str]` | 列名のリスト |
        | `self.tag_idx` | `int` | `TAG_COL` の添字 |
        | `self.body_cols` | `list[str]` | 1列目と `TAG_COL` とリストボックスの列を除いた列名(断片を入れ込める列) |
        | `self.listbox_cols` / `self.listbox_idx` | `list` | 空にする(列が変わるため、`set_listbox` をやり直す) |
        | `self.ditto_names` | `list[str]` | 空にする(列が変わるため、`merge_ditto` をやり直す) |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | リストでない、列が2つ未満、空の列名がある |
        | `ValueError` | `TAG_COL` が、2つ以上ある・1列目になっている(なくてもよい。なければ、見出しの分類タグだけになる) |

        同じ列名(例: `説明` が2回)は使える。表の列は、名前ではなく並び順で対応づける(リストボックスの列を除く)。
        """
        if not isinstance(columns, (list, tuple)) or len(columns) < 2:
            raise ValueError("get_column: 列名のリスト(2列以上)を渡してください")
        cols = [str(c).strip() for c in columns]
        if "" in cols:
            raise ValueError("get_column: 空の列名があります")
        if cols.count(self.TAG_COL) > 1:
            raise ValueError(f"get_column: タグの列({self.TAG_COL!r})が2つ以上あります: {cols}")
        if cols[0] == self.TAG_COL:
            raise ValueError(f"get_column: 1列目を {self.TAG_COL!r} にはできません(1列目は名前の列です)")
        self.columns, self.base_cols = cols, list(cols)
        self.tag_idx = cols.index(self.TAG_COL) if self.TAG_COL in cols else -1   # タグ列がなければ -1(見出しの分類タグだけ使う)
        self.body_cols = [c for i, c in enumerate(cols) if i not in (0, self.tag_idx)]
        self.listbox_cols, self.listbox_idx = [], []
        self.ditto_names = []
        return list(cols)

    def set_listbox(self, columns):
        """
        ## リストボックスに入れたい列を設定する

        列名のリストを渡す。`get_column` のあと、`build` の前に呼ぶ(何回呼んでも、最後に渡したものになる)。
        渡した列は表には出さず、上部のリストボックスの項目になる(`リストボックスの決まり` を参照)。
        空のリストを渡すと、リストボックスをやめる。

        渡した列は、表ごとに、あってもなくてもよい(`parse` が確認する)。
        `get_column` にない列名を渡してもエラーにしない(表にあれば読み、どの表にもなければ `build` が警告する)。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `columns` | `list[str]` | リストボックスに入れる列名のリスト。例: `[\"リストボックス\"]` |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 列名のリスト | `list[str]` | 設定した列名(コピー) |

        | 設定する属性 | 型 | 説明 |
        |---|---|---|
        | `self.listbox_cols` | `list[str]` | リストボックスに入れる列名 |
        | `self.listbox_idx` | `list[int]` | `self.listbox_cols` の添字 |
        | `self.columns` | `list[str]` | `get_column` の列 + `get_column` にないリストボックスの列(末尾に足す) |
        | `self.body_cols` | `list[str]` | リストボックスの列を除いた列名にする |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `get_column` がまだ呼ばれていない |
        | `ValueError` | リストでない、1列目・`TAG_COL` の指定、同じ列の重複 |
        """
        self._need_columns()
        if not isinstance(columns, (list, tuple)):
            raise ValueError("set_listbox: 列名のリストを渡してください")
        cols = [str(c).strip() for c in columns]
        bad = [c for c in cols if c in (self.base_cols[0], self.TAG_COL)]
        if bad:
            raise ValueError(f"set_listbox: 1列目と {self.TAG_COL!r} の列は指定できません: {bad}")
        dup = sorted({c for c in cols if cols.count(c) > 1})
        if dup:
            raise ValueError(f"set_listbox: 列名が重複しています: {dup}")
        # `get_column` にない列名は、表にあれば読む列として末尾に足す(表ごとに、あってもなくてもよい列になる)
        self.columns = self.base_cols + [c for c in cols if c not in self.base_cols]
        self.listbox_cols = cols
        self.listbox_idx = [self.columns.index(c) for c in cols]
        self.body_cols = [c for i, c in enumerate(self.columns)
                          if i not in (0, self.tag_idx, *self.listbox_idx)]
        return list(cols)

    # `<pre>` の中の `<code>`(属性があってもよい)。1: `<pre ...>`、2: 間の空白、3: `<code>` の属性、4: 中身、5: `</code>` のあと
    PRE_CODE = re.compile(r"(<pre\b[^>]*>)(\s*)<code(\s[^>]*)?>(.*?)</code>(\s*</pre>)", re.S | re.I)

    def set_code_lang(self, lang="vba"):
        """
        ## コードブロックを `<pre><code class="language-xxx">` にするよう設定する

        highlight.js(例: highlightjs-vba)で色付けするため、`build` の結果のすべての `<pre><code>` に、
        `class="language-xxx"` を付ける。Markdown の ```` ``` ```` のコードブロックも、HTML で書かれた `<pre><code>` も対象。
        行内のコード(`<pre>` の外の `<code>`)には付けない。`build` の前に呼ぶ。

        | 引数 | 型 | 既定値 | 説明 |
        |---|---|---|---|
        | `lang` | `str` または `None` | `"vba"` | 言語名(英数字・`_`・`+`・`-`)。例: `"vba"` → `class="language-vba"`。`None`・空なら何もしない(既定の動作) |

        | 変換の決まり | 内容 |
        |---|---|
        | `class` の追加 | `<code>` に `class` がなければ付ける。すでに `class` がある `<code>`(例: `<code class="language-text">`)は、そのまま(ブロックごとに言語を変えられる) |
        | `<br>` | `<pre>` の中の `<br>` は、改行(`\\n`)に変える。highlight.js は `<br>` タグを読まず、改行が消えるため |
        | 表示への影響 | 改行の見た目は同じ(`white-space: pre-wrap` のため)。検索は、改行を空白として扱う |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `lang` が文字列でない、または使えない文字を含む |
        """
        if not lang:
            self.code_lang = None
            return None
        if not isinstance(lang, str) or not re.fullmatch(r"[A-Za-z0-9_+-]+", lang):
            raise ValueError(f"set_code_lang: 言語名 {lang!r} は使えません(英数字・_・+・- だけ)")
        self.code_lang = lang
        return lang

    def code_blocks(self, text):
        """
        ## HTML 内の `<pre><code>` に、`class="language-xxx"` を付ける(`set_code_lang` の設定を使う)

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `text` | `str` | HTML |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | 変換後。`set_code_lang` を呼んでいなければ、`text` のまま |
        """
        if not self.code_lang:
            return text

        def sub(m):
            attrs = m.group(3) or ""
            if not re.search(r"\bclass\s*=", attrs, re.I):
                attrs += f' class="language-{self.code_lang}"'
            body = re.sub(r"<br\s*/?>", "\n", m.group(4), flags=re.I)
            return f"{m.group(1)}{m.group(2)}<code{attrs}>{body}</code>{m.group(5)}"

        return self.PRE_CODE.sub(sub, text)

    def add_note(self, heading, placeholder, show_title=True):
        """
        ## 見出しの下の内容を、注釈として HTML テンプレートのプレースホルダに入れ込むよう設定する

        Markdown の見出し(`##` など。名前が `heading` と同じもの)の下を、表の行・タグにはせず、
        説明文・表・箇条書き・コードブロックとして HTML にして、テンプレートの `__プレースホルダ__` に差し込む。
        見出しの名前は、既定では差し込む HTML の先頭に太字で付く(`show_title=False` なら付けない)。
        `build` の前に呼ぶ(何回でも呼べる)。

        | 引数 | 型 | 既定値 | 説明 |
        |---|---|---|---|
        | `heading` | `str` | (必須) | 注釈にする見出しの名前(`#` を除く) |
        | `placeholder` | `str` | (必須) | テンプレートのプレースホルダ名(`__` なし。英大文字だけ。例: `TYPES` → `__TYPES__`) |
        | `show_title` | `bool` | `True` | `True` なら見出しの名前を太字で先頭に付ける。`False` なら付けず、見出しの下の内容だけを差し込む |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | 見出しが空、プレースホルダ名が英大文字だけでない、同じ見出し・プレースホルダを2回渡した、既存のプレースホルダ(`ID` `TITLE` `NAME` `HEAD` `LISTBOX` `FILTERS` `ROWS`)と同じ、または `show_title` が `bool` でない |
        """
        heading, placeholder = str(heading).strip(), str(placeholder).strip()
        if not heading:
            raise ValueError("add_note: 見出しの名前が空です")
        if not re.fullmatch(r"[A-Z]+", placeholder) or placeholder in (
                "ID", "TITLE", "NAME", "HEAD", "LISTBOX", "FILTERS", "ROWS"):
            raise ValueError(f"add_note: プレースホルダ名 {placeholder!r} は使えません(英大文字だけ。既存の名前とは別にする)")
        if heading in self.notes or placeholder in self.notes.values():
            raise ValueError(f"add_note: {heading!r} / {placeholder!r} が重複しています")
        if not isinstance(show_title, bool):
            raise ValueError(f"add_note: show_title は True か False にしてください: {show_title!r}")
        self.notes[heading] = placeholder
        self.note_show[heading] = show_title

    def merge_same(self, count=2, ditto="〃"):
        """
        ## 1列目が同じ名前の続く行を、先頭の列だけセル結合するよう設定する

        表の中で、1列目(`plain` にした文字列)が同じ行が続いているとき、先頭の `count` 列を1つのセル(`rowspan`)にまとめる。
        残りの列(メソッド名・説明・使用例など)は、行ごとに分けたままにする。
        結合しない行(2行目以降)の、結合する列の内容は捨てる(`ditto`・`-`・空以外で、1行目と違う内容があれば警告する)。
        絞り込みで一部の行が隠れても、見えている最初の行にセルが移って結合し直される(`template.js`)。
        先頭以外の列(例: 使用例)を結合したいときは `merge_ditto` を使う。

        | 引数 | 型 | 既定値 | 説明 |
        |---|---|---|---|
        | `count` | `int` または `None` | `2` | 先頭から何列を結合するか(1列目を含む。表に出す列の数え方)。`None`・`0` なら結合しない |
        | `ditto` | `str` | `"〃"` | 「同上」の印。2行目以降の、結合する列にこの印があっても警告しない |

        | 結合する条件 | 内容 |
        |---|---|
        | 続いている | Markdown の行番号が連続している(同じ表の中)。表が変わる・間に別の行が入ると、結合しない |
        | 同じ分類 | 見出しの経路が同じ |
        | 同じ名前 | 1列目が同じ(空・`-` は除く) |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `count` が整数でない・負・表に出す列の数より多い |
        """
        if count in (None, 0):
            self.merge = 0
            return 0
        self._need_columns()
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError("merge_same: count は 0 以上の整数にしてください")
        if count > len(self.shown(self.columns)):
            raise ValueError(f"merge_same: count={count} が、表に出す列の数({len(self.shown(self.columns))})より多いです")
        self.merge, self.ditto = count, ditto
        return count

    def merge_ditto(self, columns):
        """
        ## 指定した列で、セルが `〃` の行を、上の行のセルとセル結合するよう設定する

        `merge_same` は、1列目が同じ行が続くときに、先頭の列だけを結合する。
        この設定は、それ以外の列(例: 使用例)を対象にする。結合する行は、1列目の名前ではなく、セルに書いた印で決める。
        指定した列のセルに、`self.ditto`(既定は `〃`。`merge_same` の引数 `ditto` で変えられる)だけを書いた行は、上の行のセルと結合する。
        上の行も `〃` のときは、さらに上へつながる(`〃` でない、いちばん近い行のセルが、結合したセルの内容になる)。
        `get_column`(と `set_listbox`)のあと、`build` の前に呼ぶ(何回呼んでも、最後に渡したものになる)。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `columns` | `list[str]` | 結合する列の名前のリスト。表に出す列の名前で指定する(例: `["使用例"]`)。空のリストを渡すと、結合をやめる |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 列名のリスト | `list[str]` | 設定した列名(コピー) |

        | 結合する条件 | 内容 |
        |---|---|
        | 続いている | `〃` の行が、上の行と Markdown の行番号が連続している(同じ表の中) |
        | 同じ分類 | 見出しの経路が同じ |
        | 1列目 | 上の行と同じ名前でなくてもよい |
        | 他の列 | 結合しない列は、行ごとのまま(同じ行に、`merge_same` の結合が重なってもよい) |

        | 設定する属性 | 型 | 説明 |
        |---|---|---|
        | `self.ditto_names` | `list[str]` | 結合する列の名前(列の位置は、`ditto_cols` がそのつど調べる) |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `get_column` がまだ呼ばれていない |
        | `ValueError` | リストでない、1列目の指定、表に出す列にない名前、同じ名前の列が2つ以上ある(`説明` など)、同じ列の重複 |

        結合先がない `〃`(上の行がない・行が離れている・分類が違う)と、`merge_same` で結合する列との重複は、`build` のときにエラーにする。
        """
        if not columns:
            self.ditto_names = []
            return []
        self._need_columns()
        if not isinstance(columns, (list, tuple)):
            raise ValueError("merge_ditto: 列名のリストを渡してください")
        names = [str(c).strip() for c in columns]
        shown = self.shown(self.columns)
        for n in names:
            if n == shown[0]:
                raise ValueError(f"merge_ditto: 1列目 {n!r} は指定できません(1列目は merge_same で結合します)")
            if shown.count(n) != 1:
                raise ValueError(
                    f"merge_ditto: 列 {n!r} が、表に出す列に {shown.count(n)} 個あります(1個だけの名前で指定してください): {shown}")
        dup = sorted({n for n in names if names.count(n) > 1})
        if dup:
            raise ValueError(f"merge_ditto: 列名が重複しています: {dup}")
        self.ditto_names = names
        return list(names)

    def ditto_cols(self):
        """
        ## `merge_ditto` で指定した列の名前を、表に出す列の中での位置にする

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 位置のリスト | `list[int]` | `shown` の結果の中での位置(`merge_ditto` で渡した順。1列目が 0) |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | 列の名前が、表に出す列になくなった(`merge_ditto` のあとに `set_listbox` などで列を変えたとき) |
        """
        shown = self.shown(self.columns)
        miss = [n for n in self.ditto_names if shown.count(n) != 1]
        if miss:
            raise ValueError(f"merge_ditto: 列 {miss} が、表に出す列にありません(merge_ditto は、列を決めたあとに呼んでください)")
        return [shown.index(n) for n in self.ditto_names]

    def allow_other_tables(self, on=True):
        """
        ## 列構成の違う表を、エラーにせず、見出しごとに1行にまとめる

        `get_column` の列と違う見出し行の表(例: 型の一覧・優先順位の表)があるとき、
        その見出しの下の内容(次の見出しまで。表・説明文)を HTML にして、全列を結合した1行に入れる。
        その行は、見出しの分類タグで絞り込め、キーワード検索の対象にもなる。1列目には見出しの名前が出る。

        | 引数 | 型 | 既定値 | 説明 |
        |---|---|---|---|
        | `on` | `bool` | `True` | `False` なら、列が違う表はエラーにする(既定) |

        同じ見出しの下に、通常の表と列構成の違う表が混ざっている、または列構成の違う表が2つあるとエラー。
        """
        self.other_tables = bool(on)
        return self.other_tables

    def blocks_html(self, lines):
        """
        ## Markdown の行(見出しの下の内容)を、HTML のかたまりにする

        注釈(`add_note`)と、列構成の違う表の行(`allow_other_tables`)に使う。

        | 書き方 | 変換後 |
        |---|---|
        | 空行で区切られた文 | `<p>`(行ごとに `<br>`) |
        | `|` で始まる行のまとまり | 表(`table_html`) |
        | ```` ``` ```` または `~~~` で囲んだ行 | `<pre><code>`(中身は HTML エスケープ) |
        | `-` `*` `+` または `1.` で始まる行 | 箇条書き(`<ul>` / `<ol>`) |
        | `#` で始まる行 | 太字の小見出し |
        | 行内の `` `x` `` と `**x**` | `md_inline` のとおり |

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `lines` | `list[str]` | Markdown の行 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | 変換後の文字列(空なら `""`) |
        """
        if self.clean_ng:                                  # 注釈・まとめた表の行にも、表の行と同じ確認をする
            for ln in lines:
                m = self.clean_ng.search(ln)
                if m:
                    raise ValueError(
                        f"{os.path.basename(self.src)} の注釈・まとめた表に、余分な情報 {m.group(0)!r} が残っています: {ln.strip()[:40]}")
        out, par, i, n = [], [], 0, len(lines)

        def flush():
            if par:
                out.append('<p class="mb-1">' + "<br>".join(self.md_inline(x.strip()) for x in par) + "</p>")
                par.clear()

        while i < n:
            ln = lines[i]
            if not ln.strip():
                flush()
                i += 1
                continue
            fm = self.FENCE.match(ln)
            if fm:
                flush()
                j, buf = i + 1, []
                while j < n and not lines[j].strip().startswith(fm.group(1)):
                    buf.append(lines[j])
                    j += 1
                out.append('<pre class="mb-2"><code>' + html.escape("\n".join(buf), quote=False) + "</code></pre>")
                i = j + 1
                continue
            if ln.lstrip().startswith("|"):
                flush()
                j = i
                while j < n and lines[j].lstrip().startswith("|"):
                    j += 1
                out.append(self.table_html(lines[i:j]))
                i = j
                continue
            hm = self.HEAD.match(ln)
            if hm:
                flush()
                out.append(f'<div class="fw-bold mt-2 mb-1">{self.md_inline(hm.group(2))}</div>')
                i += 1
                continue
            lm = re.match(r"\s*([-*+]|\d+\.)\s+(.*)", ln)
            if lm:
                flush()
                ordered = lm.group(1)[0].isdigit()
                items = []
                while i < n and (lm := re.match(r"\s*([-*+]|\d+\.)\s+(.*)", lines[i])):
                    items.append(f"<li>{self.md_inline(lm.group(2).strip())}</li>")
                    i += 1
                tag = "ol" if ordered else "ul"
                out.append(f'<{tag} class="mb-2">{"".join(items)}</{tag}>')
                continue
            par.append(ln)
            i += 1
        flush()
        return "\n".join(out)

    def table_html(self, lines):
        """
        ## Markdown の表の行を、HTML の `<table>` にする

        1行目は見出し行(`<thead>`)。区切り行(`| --- |`)は読み飛ばす。セルは `md_inline` で変換する。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `lines` | `list[str]` | `|` で始まる行(見出し行・区切り行・本文の行) |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | `<table class="table table-sm table-bordered w-auto mb-2">…</table>` |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | 本文の行のセルの数が、見出し行と違う |
        """
        rows = [self.split_cells(x) for x in lines if not self.SEPARATOR.match(x.strip())]
        if not rows:
            return ""
        head, body = rows[0], rows[1:]
        for r in body:
            if len(r) != len(head):
                raise ValueError(f"表の行のセルが {len(r)} 個です(見出し行は {len(head)} 個): {' | '.join(r)[:60]}")
        th = "".join(f"<th>{self.md_inline(c)}</th>" for c in head)
        trs = "".join("<tr>" + "".join(f"<td>{self.md_inline(c)}</td>" for c in r) + "</tr>" for r in body)
        return (f'<table class="table table-sm table-bordered w-auto mb-2">'
                f"<thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>")

    def note_html(self, heading):
        """
        ## 注釈(`add_note`)の HTML を返す

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `heading` | `str` | 注釈の見出しの名前 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | 見出しの名前(太字)と、`blocks_html` の結果。`add_note` で `show_title=False` にした見出しは、見出しの名前を付けず `blocks_html` の結果だけ |
        """
        body = self.blocks_html(self.note_lines.get(heading, []))
        if not self.note_show.get(heading, True):
            return body
        return f'<div class="fw-bold mb-1">{html.escape(heading)}</div>\n{body}'

    def groups_of(self, rows):
        """
        ## セル結合の指示を、行ごと・列ごとに返す

        次の2つの結合を見つけて、1つの指示にまとめる。2つは同じ行に重なってよい(例: 先頭2列は1列目が同じ行すべて、使用例は一部の行だけ)。

        | 結合 | 設定 | 結合する行 | 結合する列 | グループ名 |
        |---|---|---|---|---|
        | 同じ名前の続く行 | `merge_same` | 1列目が同じ行が続く | 先頭から `self.merge` 列 | `g1` `g2` … |
        | `〃` の行 | `merge_ditto` | 指定した列のセルが `〃` の行を、上の行につなげる | 指定した列(列ごとに別のグループ) | `d1` `d2` … |

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `rows` | `list[tuple[int, list[str], list[str]]]` | `inject` のあとの行リスト |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 指示のリスト | `list[dict[int, dict]]` | `rows` と同じ並び。行ごとに、`shown` の結果の中での列の位置 → 指示。結合しない行は空の `dict` |

        | 指示のキー | 型 | 説明 |
        |---|---|---|
        | `id` | `str` | グループ名(`g1` `d1` など) |
        | `first` | `bool` | グループの先頭の行か(先頭の行だけがセルを出す) |
        | `span` | `int` | グループの行数(`rowspan` になる) |

        結合の条件は `merge_same` と `merge_ditto` を参照。
        `merge_same` では、2行目以降の、結合する列の内容が1行目と違えば、`self.warnings` に警告を足す。

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `〃` の結合先がない(上の行がない・行が離れている・見出しの経路が違う・`RefRow` の行) |
        | `ValueError` | `merge_ditto` の列が、`merge_same` で結合する先頭の列と重なっている |
        """
        out = [{} for _ in rows]
        base = os.path.basename(self.src)
        text = lambda c, j: self.plain(self.md_inline(self.shown(c)[j]))
        dcols = self.ditto_cols()
        both = sorted(set(range(self.merge)) & set(dcols))
        if both:
            raise ValueError(
                f"merge_ditto: 列 {[self.shown(self.columns)[j] for j in both]} は、merge_same({self.merge}) で結合する先頭の列と重なっています")
        if self.merge >= 1:
            key = lambda c: text(c, 0)
            runs, cur = [], []
            for i, (no, c, path) in enumerate(rows):
                ok = (cur and not isinstance(c, RefRow) and not isinstance(rows[cur[-1]][1], RefRow)
                      and no == rows[cur[-1]][0] + 1 and path == rows[cur[-1]][2]
                      and key(c) not in ("", "-") and key(c) == key(rows[cur[-1]][1]))
                if ok:
                    cur.append(i)
                else:
                    if cur:
                        runs.append(cur)
                    cur = [i]
            if cur:
                runs.append(cur)
            for g, run in enumerate(r for r in runs if len(r) > 1):
                first = self.shown(rows[run[0]][1])
                for k, i in enumerate(run):
                    for j in range(self.merge):
                        out[i][j] = {"id": f"g{g + 1}", "first": k == 0, "span": len(run)}
                    if k == 0:
                        continue
                    for j in range(1, self.merge):
                        v = text(rows[i][1], j)
                        if v not in ("", "-", self.ditto) and v != self.plain(self.md_inline(first[j])):
                            self.warnings.append(
                                f"{key(rows[i][1])}({base} {rows[i][0]}行目): "
                                f"セル結合で、{j + 1}列目の内容 {v!r} を捨てます(1行目と違います)")
        n = 0
        for j in dcols:
            runs, cur = [], []
            for i, (no, c, path) in enumerate(rows):
                if isinstance(c, RefRow):
                    if cur:
                        runs.append(cur)
                    cur = []
                    continue
                if text(c, j) != self.ditto:
                    if cur:
                        runs.append(cur)
                    cur = [i]
                    continue
                last = rows[cur[-1]] if cur else None
                if not (last and no == last[0] + 1 and path == last[2]):
                    raise ValueError(
                        f"{text(c, 0)}({base} {no}行目): 列 {self.shown(self.columns)[j]!r} の {self.ditto!r} の"
                        f"結合先(上の行のセル)がありません(上の行がない・行が離れている・見出しが違う)")
                cur.append(i)
            if cur:
                runs.append(cur)
            for run in (r for r in runs if len(r) > 1):
                n += 1
                for k, i in enumerate(run):
                    out[i][j] = {"id": f"d{n}", "first": k == 0, "span": len(run)}
        return out

    def _need_columns(self):
        """
        ## 列が設定済みか確認する

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `get_column` がまだ呼ばれていない |
        """
        if not self.columns:
            raise ValueError("列が設定されていません。先に get_column([...]) を呼んでください")

    def find_title(self):
        """
        ## Markdown の最初の `#` の見出しを探す

        コードブロックの中は読まない。

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 見出し | `str` | 最初の `#`(1つだけ)の見出しの文字列。なければ空文字列 |
        """
        fence = False
        with open(self.src, encoding="utf-8") as f:
            for ln in f.read().splitlines():
                if self.FENCE.match(ln):
                    fence = not fence
                    continue
                m = None if fence else self.HEAD.match(ln)
                if m and len(m.group(1)) == 1:
                    return m.group(2)
        return ""

    @staticmethod
    def make_id(text, fallback):
        """
        ## 文字列から、ID に使える文字列を作る

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `text` | `str` | 元の文字列(最初の `#` の見出しなど) |
        | `fallback` | `str` | `text` から何も作れなかったときの文字列(入力ファイルの名前) |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | ID | `str` | 英数字・`-`・`_` だけ。先頭が数字なら `p` を付ける。何も作れなければ `app` |
        """
        for s in (text, fallback):
            s = re.sub(r"[^A-Za-z0-9_-]+", "-", s or "").strip("-")
            if s:
                return s if not s[0].isdigit() else "p" + s
        return "app"

    @staticmethod
    def plain(s):
        """
        ## HTMLタグを除去した検索用の文字列を返す

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `s` | `str` | HTML断片 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 文字列 | `str` | タグ除去・空白正規化済み |
        """
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()

    @staticmethod
    def split_cells(line):
        r"""
        ## 表の1行をセルに分ける

        セル内の `\|`(エスケープした縦線)は区切りにせず、`|` に戻す。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `line` | `str` | `|` で始まり `|` で終わる1行 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | セルのリスト | `list[str]` | 前後の空白は除去済み |
        """
        parts = re.split(r"(?<!\\)\|", line.strip())
        return [p.strip().replace("\\|", "|") for p in parts[1:-1]]

    def parse(self):
        """
        ## Markdown を、見出しの経路つきの行データにする

        見出し(`#` の数に上限なし)で、いまの見出しの経路(大分類・分類・小分類…)を追う。
        `#`(1つ)は、プロジェクト名や説明で、経路を空にする。見出しと表以外の行(箇条書き・説明文)と、
        コードブロックの中は読み飛ばす。

        表は、空行や他の行で区切られたひとまとまりごとに、1行目を見出し行として `self.columns` と照合し、
        区切り行(`| ---`)は読み飛ばす。区切り行の列数は確認しない。
        リストボックスの列(`set_listbox`)は、表ごとにあってもなくてもよい。ない表の行は、その列を空として扱う
        (リストボックスの列を除いた列は、`get_column` と同じ並びで、すべてなければならない)。

        表のない見出しも、分類タグとして使えるよう、見出しの経路を `self.heads` に出現順で記録する。
        1列目の先頭に `#` を付けた行は、その用語の経路(見出しの経路 + 用語名)も、同じ `self.heads` に記録する(`mark_term` を参照)。

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 行リスト | `list[tuple[int, list[str], list[str]]]` | (Markdown の行番号, 列数ぶんのセル, 経路 `[大分類]` `[大分類, 分類]` …) |

        | 設定する属性 | 型 | 説明 |
        |---|---|---|
        | `self.heads` | `list[list[str]]` | 見出しと用語タグの経路。表の有無にかかわらず、出現順に並べる。用語タグの経路は、末尾が用語名 |
        | `self.head_names` | `set[str]` | 見出しの名前(用語タグを除く) |
        | `self.terms` | `dict[str, int]` | 用語タグの名前 → 宣言した Markdown の行番号 |
        | `self.own` | `dict[int, str]` | 用語タグを宣言した行の、Markdown の行番号 → その用語タグの名前 |
        | `self.listbox_seen` | `set[str]` | どれかの表の見出し行にあった、リストボックスの列名(`build` が、どの表にもない列を警告するのに使う) |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `get_column` が呼ばれていない |
        | `ValueError` | `##` より前、または `#` の下に表がある |
        | `ValueError` | 1つ上の階層の見出しがない(`##` の次が `####` など) |
        | `ValueError` | 表の1行目が列名と違う(リストボックスの列の有無は除く。`allow_other_tables` を呼ぶと、エラーにせず1行にまとめる)、または行のセルの数がその表の列の数と違う |
        | `ValueError` | 注釈の見出し(`add_note`)が Markdown にない・2つある |

        注釈の見出し(`add_note`)の下は、表・タグにせず、行を `self.note_lines` に集める(`build` が HTML にする)。
        列構成の違う表(`allow_other_tables`)は、見出しの下の内容を `RefRow`(1行)にまとめる。
        """
        self._need_columns()
        rows, stack = [], []   # stack = いまの見出しの経路
        self.heads, self.head_names, self.terms, self.own = [], set(), {}, {}
        self.note_lines = {}
        with open(self.src, encoding="utf-8") as f:
            lines = f.read().splitlines()
        fence, in_table, hdr, hdr_core = False, False, [], []
        self.listbox_seen = set()
        special = {self.TAG_COL, *self.listbox_cols}          # 同じ名前を2回使えない列
        core = [c for c in self.columns if c not in self.listbox_cols]
        note, note_depth, ref_done = None, 0, False
        no = 0
        while no < len(lines):
            ln = lines[no]
            no += 1                                           # no = 行番号(1始まり)
            if self.FENCE.match(ln):
                fence, in_table = not fence, False
                if note:
                    self.note_lines[note].append(ln)
                continue
            if fence:
                if note:
                    self.note_lines[note].append(ln)
                continue
            m = self.HEAD.match(ln)
            if m:
                in_table = False
                depth, title = len(m.group(1)), m.group(2)
                if note and depth > note_depth:               # 注釈の見出しの下の見出し(注釈の中身)
                    self.note_lines[note].append(ln)
                    continue
                note, ref_done = None, False
                if title in self.notes and depth > 1:         # 注釈の見出し: 表・タグにせず、中身を集める
                    if title in self.note_lines:
                        raise ValueError(f"{no}行目: 注釈の見出し「{title}」が2つあります")
                    note, note_depth = title, depth
                    self.note_lines[title] = []
                    continue
                if depth == 1:
                    stack = []
                    continue
                if len(stack) < depth - 2:
                    raise ValueError(
                        f"{no}行目: 「{title}」の前に、1つ上の階層の見出し({'#' * (depth - 1)})がありません")
                stack = stack[:depth - 2] + [title]
                self.heads.append(list(stack))      # 表がなくても、見出しをタグにする
                self.head_names.add(title)
                continue
            if note:                                          # 注釈の中身(説明文・表)は、そのまま集める
                self.note_lines[note].append(ln)
                continue
            if not ln.startswith("|"):
                in_table = False
                continue
            if not stack:
                raise ValueError(f"{no}行目: 表が大分類(##)の外にあります")
            if self.SEPARATOR.match(ln):
                continue
            cells = self.split_cells(ln)
            if not in_table:                        # 表の1行目は見出し行
                in_table = True
                hdr = [self.plain(c) for c in cells]
                hdr_core = [c for c in hdr if c not in self.listbox_cols]
                if any(hdr.count(c) > 1 for c in special):
                    raise ValueError(
                        f"{no}行目: 表の見出し行 {hdr} に、同じ名前を2回使えない列({sorted(special)})が重なっています")
                if hdr_core != core:
                    if not self.other_tables:
                        raise ValueError(
                            f"{no}行目: 表の見出し行 {hdr} が、列 {core}(リストボックスの列 {self.listbox_cols} は、"
                            f"あってもなくてもよい)と一致しません")
                    # 列構成の違う表: 見出しの下の内容(次の見出しまで)を、表全体で1行にまとめる
                    start = no - 1
                    while start > 0 and not self.HEAD.match(lines[start - 1]):
                        start -= 1
                    end = no - 1
                    while end < len(lines) and not self.HEAD.match(lines[end]):
                        end += 1
                    body = lines[start:end]
                    for b in body:
                        if b.startswith("|") and not self.SEPARATOR.match(b):
                            names = [self.plain(c) for c in self.split_cells(b)]
                            if [c for c in names if c not in self.listbox_cols] == core:
                                raise ValueError(
                                    f"{no}行目: 列構成の違う表と、通常の表(列 {core})が、同じ見出しの下にあります"
                                    f"(見出しを分けてください)")
                    if ref_done:
                        raise ValueError(f"{no}行目: 列構成の違う表が、同じ見出しの下に2回あります(見出しを分けてください)")
                    ref_done = True
                    row = RefRow([stack[-1]] + [""] * (len(self.columns) - 1))
                    row.html = self.blocks_html(body)
                    rows.append((no, row, list(stack)))
                    no, in_table = end, False
                    continue
                self.listbox_seen |= set(hdr) & set(self.listbox_cols)
                continue
            if len(cells) != len(hdr):
                raise ValueError(
                    f"{no}行目: セルが {len(cells)} 個です(この表の列は {len(hdr)} 個): {ln[:60]}")
            # 表にない列は空にする。リストボックスの列は名前で、それ以外は(同じ名前があるので)並び順で対応づける
            pos = [i for i, c in enumerate(hdr) if c not in self.listbox_cols]
            k, full = 0, []
            for c in self.columns:
                if c in self.listbox_cols:
                    full.append(cells[hdr.index(c)] if c in hdr else "")
                else:
                    full.append(cells[pos[k]])
                    k += 1
            rows.append((no, self.mark_term(no, full, stack), list(stack)))
        missing = [t for t in self.notes if t not in self.note_lines]
        if missing:
            raise ValueError(f"注釈の見出し {missing} が、{os.path.basename(self.src)} にありません")
        return rows

    def mark_term(self, no, cells, path):
        """
        ## 1列目の先頭の印(`#`)を外し、その用語をタグとして登録する

        印のない行は、何もせずそのまま返す。

        | 規則 | 内容 |
        |---|---|
        | 印 | 1列目の先頭の `TERM_MARK`(`#`) |
        | タグ名 | 印の次から、最初の `<br>` または `(` `（` の前まで(HTML タグ・前後の空白は除く) |
        | 表示 | 印だけ外して、セルの残りはそのまま使う |
        | 木での位置 | その行の見出しの経路の下(`self.heads` に `path + [名前]` を加える) |

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `no` | `int` | Markdown の行番号(エラーメッセージ・`self.own` 用) |
        | `cells` | `list[str]` | 列数ぶんのセル |
        | `path` | `list[str]` | その行の見出しの経路 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | セルのリスト | `list[str]` | 印を外したセル(印がなければ、渡したものと同じ) |

        | 設定する属性 | 型 | 説明 |
        |---|---|---|
        | `self.terms` | `dict[str, int]` | タグ名 → 行番号を加える |
        | `self.own` | `dict[int, str]` | 行番号 → タグ名を加える |
        | `self.heads` | `list[list[str]]` | `path + [タグ名]` を加える |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | 印の後ろに用語がない、または同じタグ名が別の行にもある |
        """
        if not cells[0].startswith(self.TERM_MARK):
            return cells
        body = cells[0][len(self.TERM_MARK):].lstrip()
        name = self.plain(self.md_inline(self.TERM_END.split(body, 1)[0]))
        base = os.path.basename(self.src)
        if not name:
            raise ValueError(f"{base} {no}行目: 用語タグの印({self.TERM_MARK})の後ろに、用語がありません")
        if name in self.terms:
            raise ValueError(f"用語タグ {name!r} が、{base} {self.terms[name]}行目と {no}行目の両方にあります")
        self.terms[name], self.own[no] = no, name
        self.heads.append(path + [name])
        return [body] + cells[1:]

    def class_tree(self, all_paths):
        """
        ## 見出しと用語タグの経路から、分類の木(入れ子)を作る

        表のない見出しも木に入れる(`build` が `self.heads` を渡す)。
        用語タグは、その用語の見出しの経路の下に入る。
        同じ名前が、次のように重なっているとエラーにする。
        1件だけでも上部のボタンに出すため、件数による足切りはしない。

        | 重なり | 理由 |
        |---|---|
        | 別の見出し(別の大分類を含む)の下に、同じ名前の分類がある | 1つのタグが2か所に出て、どちらか分からなくなる |
        | 大分類と、別の見出しの下の分類が同じ名前 | 同上 |
        | 見出しと用語タグが同じ名前 | 見出しの分類なのか、用語への関連なのか、分からなくなる |
        | 特徴のタグ名と同じ | 系統をまたいで同じタグ名になる |

        同じ見出しが同じ経路で2回出てくるのは、重なりとしない。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `all_paths` | `list[list[str]]` | 見出しと用語タグの経路(`self.heads`)。出現順 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 木 | `dict[str, dict]` | 名前 → その下の木(入れ子)。最上位が大分類で、末端は空の `dict`。すべて初めて出てきた順 |

        | 設定する属性 | 型 | 説明 |
        |---|---|---|
        | `self.path_of` | `dict[str, list[str]]` | タグ名(見出し・用語タグ) → 大分類からそのタグまでの経路。`tags_of` が `タグ` 列の名前を引くのに使う |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | 上の表の重なりがある |
        """
        tree, parent, path_of = {}, {}, {}
        where = lambda p: "大分類" if p is None else f"{p!r} の下"
        for path in all_paths:
            node = tree
            for i, t in enumerate(path):
                up = path[i - 1] if i else None
                if parent.setdefault(t, up) != up:
                    raise ValueError(f"分類タグ {t!r} が、{where(parent[t])} と {where(up)} の両方に使われています")
                node = node.setdefault(t, {})
                path_of.setdefault(t, path[:i + 1])
        both = sorted(set(self.terms) & self.head_names)
        if both:
            raise ValueError(f"用語タグが、見出しと同じ名前になっています: {both}")
        clash = sorted(set(path_of) & set(self.feature))
        if clash:
            raise ValueError(f"分類タグが、特徴のタグ名と重なっています: {clash}")
        self.path_of = path_of
        return tree

    def tags_of(self, no, cells, path):
        """
        ## 行のタグを系統ごとに返す

        見出しの経路に、自分自身の用語タグと、`タグ` 列(コンマ区切り)のタグを加える。`タグ` 列の名前は、次のように振り分ける。

        | `タグ` 列の名前 | 振り分け先 | 加わるタグ |
        |---|---|---|
        | 用語タグ(`self.terms` にある) | 分類 | その用語の所属する分類(大分類は `TERM_UP_TOP` が `True` のときだけ)と、用語タグ |
        | 見出しの名前(`self.path_of` にある) | 分類 | 大分類からその見出しまでの経路の全要素(再帰的に付く) |
        | `self.feature` にある名前 | 特徴 | `self.feature` の順に並べる |
        | どれでもない | (エラー) | 誤字を見つけるため |

        分類には、自分の経路にあるものを重ねない。自分自身が用語タグの行(`self.own` にある行)には、その用語タグも付く。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `no` | `int` | Markdown の行番号(エラーメッセージ・`self.own` 用) |
        | `cells` | `list[str]` | 列数ぶんのセル |
        | `path` | `list[str]` | その行の見出しの経路 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | タプル | `tuple[list, list]` | (分類のタグ, 特徴のタグ)。分類は経路の全要素 + 自身の用語タグ + `タグ` 列から加わるタグ |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `タグ` 列に、見出し・用語タグ・`self.feature` のどれにもない名前がある |
        """
        raw = cells[self.tag_idx] if self.tag_idx >= 0 else ""      # タグ列がなければ、見出しの分類タグだけ
        names = [t.strip() for t in raw.split(",") if t.strip() not in ("", "-")]
        cls, feats = list(path), []
        add = lambda xs: cls.extend(x for x in xs if x not in cls)
        if no in self.own:
            add([self.own[no]])
        for t in dict.fromkeys(names):  # 同じ名前の重複は除く(書いた順は保つ)
            if t in self.terms:
                up = self.path_of[t][:-1]
                add((up if self.TERM_UP_TOP else up[1:]) + [t])
            elif t in self.path_of:
                add(self.path_of[t])
            elif t in self.feature:
                feats.append(t)
            else:
                feature = ", ".join(self.feature) or "なし"
                raise ValueError(
                    f"{self.plain(self.md_inline(cells[0]))}({os.path.basename(self.src)} {no}行目): "
                    f"タグ {t!r} は、見出しの名前にも、用語タグ(1列目の先頭に {self.TERM_MARK})にも、"
                    f"特徴のタグ名({feature})にもありません")
        return cls, sorted(feats, key=self.feature.index)

    def shown(self, cells):
        """
        ## 表に出す列のセルだけを取り出す

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `cells` | `list[str]` | 列数ぶんのセル |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | セルのリスト | `list[str]` | `タグ` 列とリストボックスの列を除いたセル(列の順のまま。先頭は1列目) |
        """
        return [c for i, c in enumerate(cells) if i != self.tag_idx and i not in self.listbox_idx]

    def check_clean(self, no, cells):
        """
        ## 残っていてはいけない文字列がないか確認する

        `clean_ng`(コンストラクタで渡した正規表現)がなければ、何もしない。
        `タグ` 列は対象にしない(タグ名は `tags_of` が確認する)。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `no` | `int` | Markdown の行番号(エラーメッセージ用) |
        | `cells` | `list[str]` | 列数ぶんのセル |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | `clean_ng` にマッチする文字列がある |
        """
        if not self.clean_ng:
            return
        m = self.clean_ng.search(self.plain(" ".join(self.shown(cells))))
        if m:
            raise ValueError(
                f"{self.plain(self.md_inline(cells[0]))}({os.path.basename(self.src)} {no}行目): "
                f"余分な情報 {m.group(0)!r} が残っています")

    def check_tags(self, no, cells, feats):
        """
        ## 特徴タグが、他の列の内容と食い違っていないか確認する

        `self.feature_check` にある特徴タグだけが対象。食い違っていてもエラーにはせず、警告の文字列を返す(`タグ` 列を正とするため)。

        | `feature_check` の形 | 内容 |
        |---|---|
        | キー | 特徴タグ名 |
        | 値 | `(列名のタプル, 正規表現 または None)` |
        | 正規表現が `None` | 指定した列のどれかが、`-` でも空でもなければ「内容あり」 |
        | 正規表現がある | 指定した列の文字列(HTML タグ除去済み)に、正規表現がマッチすれば「内容あり」 |

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `no` | `int` | Markdown の行番号(警告用) |
        | `cells` | `list[str]` | 列数ぶんのセル |
        | `feats` | `list[str]` | `tags_of` が返した、その行の特徴タグ |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 警告のリスト | `list[str]` | 食い違いごとに1件。なければ空リスト |
        """
        warns = []
        for tag, (cols, rx) in self.feature_check.items():
            vals = [cells[self.columns.index(c)] for c in cols]
            if rx is None:
                expect = any(v not in ("-", "") for v in vals)
            else:
                expect = bool(re.search(rx, self.plain(" ".join(vals))))
            if expect != (tag in feats):
                warns.append(
                    f"{self.plain(self.md_inline(cells[0]))}({os.path.basename(self.src)} {no}行目): "
                    + (f"{tag!r} の内容があるのに、タグ列にありません" if expect
                       else f"タグ列に {tag!r} がありますが、内容がありません"))
        return warns

    # セル内の Markdown の記号。HTML(`<pre>…</pre>`・`<code>…</code>`)は、そのまま残す。
    MD_TOKEN = re.compile(
        r"(?P<raw><pre\b.*?</pre>|<code\b.*?</code>)"
        r"|```(?P<fence>.*?)```"
        r"|`(?P<code>[^`\n]+)`",
        re.S | re.I)

    @staticmethod
    def md_inline(s):
        r"""
        ## セル内の Markdown を HTML にする

        | 書き方 | 変換後 | 補足 |
        |---|---|---|
        | `<pre>…</pre>`・`<code>…</code>`(HTML で書かれたもの) | そのまま | 中の `` ` `` や `**` は変換しない |
        | ```` ```言語<br>行1<br>行2``` ```` | `<pre><code>行1\n行2</code></pre>` | セル内では改行を `<br>` で書く。先頭の行が `vb` `vba` `vbs` `bas` `basic` `text` `plain` `none` だけなら言語名として捨てる。中身は HTML エスケープ |
        | ```` ```x``` ```` | `<code>x</code>` | 1行だけのときは、行内のコード |
        | `` `x` `` | `<code>x</code>` | 中身は HTML エスケープする。中の `**` は強調にしない |
        | `**x**` | `<strong>x</strong>` | コードの外(コードを囲む強調も可) |

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `s` | `str` | セルの内容 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | 変換後の文字列 |
        """
        stash = []

        def keep(m):
            if m.group("raw") is not None:
                h = m.group("raw")
            elif m.group("fence") is not None:
                lines = re.split(r"<br\s*/?>|\r?\n", m.group("fence"))
                multi = len(lines) > 1
                if multi and lines[0].strip().lower() in ("", "vb", "vba", "vbs", "bas", "basic", "text", "plain", "none"):
                    lines = lines[1:]                      # 先頭の言語名(決まった名前だけ)
                if multi and lines and not lines[-1].strip():
                    lines.pop()                            # 閉じる ``` だけの行
                text = "\n".join(lines)
                h = (f"<pre><code>{html.escape(text, quote=False)}</code></pre>" if multi
                     else f"<code>{html.escape(text.strip(), quote=False)}</code>")
            else:
                h = f"<code>{html.escape(m.group('code'), quote=False)}</code>"
            stash.append(h)
            return f"\x00{len(stash) - 1}\x00"

        t = TableMD2HTML.MD_TOKEN.sub(keep, s)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        return re.sub(r"\x00(\d+)\x00", lambda m: stash[int(m.group(1))], t)

    def load_fragments(self):
        """
        ## 断片ファイルを、差し込み指示コメントごとに分ける

        `self.fragments` のファイルを順に読み、`<!-- into: … -->` ごとに、次の指示コメントまでの HTML を1件にする。
        そのあとに、`add_element` で文字列として追加された断片(`self.extra`)を、追加した順に加える。

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 断片のリスト | `list[dict]` | ファイルの順・書いた順。空なら空リスト |

        | 戻り値の要素のキー | 型 | 説明 |
        |---|---|---|
        | `term` | `str` | 差し込み先の1列目の値 |
        | `col` | `str` | 差し込み先の列名(`self.body_cols` のどれか) |
        | `at` | `str` | 位置(`end` `start`) |
        | `html` | `str` | 差し込む HTML(前後の空白は除去済み) |
        | `where` | `str` | `ファイル名 N行目`(エラーメッセージ用) |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | 最初の指示コメントより前に、コメント以外の内容がある |
        | `ValueError` | 指示コメントに、`into` の値がない・未知のキー・`col` や `at` の値が不正 |
        | `ValueError` | 指示コメントの後ろに HTML がない |
        | `ValueError` | `add_element` で渡した `col` が、使えない列名 |
        """
        frags = []
        for p in self.fragments:
            text, name = self._read(p), os.path.basename(p)
            marks = list(self.FRAG_DIRECTIVE.finditer(text))
            head = text[:marks[0].start()] if marks else text
            if re.sub(r"<!--.*?-->", "", head, flags=re.S).strip():
                raise ValueError(f"{name}: 最初の指示コメント(<!-- into: … -->)より前に、内容があります")
            for i, m in enumerate(marks):
                where = f"{name} {text.count(chr(10), 0, m.start()) + 1}行目"
                parts = [s.strip() for s in m.group(1).split(";")]
                opt = {"col": self.body_cols[0] if self.body_cols else "", "at": "end"}
                for s in parts[1:]:
                    k, sep, v = s.partition(":")
                    if not sep or k.strip() not in opt:
                        raise ValueError(f"{where}: 指示 {s!r} が分かりません(使えるキー: col, at)")
                    opt[k.strip()] = v.strip()
                if not parts[0]:
                    raise ValueError(f"{where}: into の値がありません")
                if opt["col"] not in self.body_cols:
                    raise ValueError(f"{where}: col {opt['col']!r} は使えません({', '.join(self.body_cols)})")
                if opt["at"] not in self.FRAG_AT:
                    raise ValueError(f"{where}: at {opt['at']!r} は使えません({', '.join(self.FRAG_AT)})")
                end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
                body = text[m.end():end].strip()
                if not body:
                    raise ValueError(f"{where}: 指示コメントの後ろに HTML がありません")
                frags.append({"term": parts[0], "col": opt["col"], "at": opt["at"], "html": body, "where": where})
        for e in self.extra:
            col = e["col"] or (self.body_cols[0] if self.body_cols else "")
            if col not in self.body_cols:
                raise ValueError(f"{e['where']}: col {col!r} は使えません({', '.join(self.body_cols)})")
            frags.append({**e, "col": col})
        return frags

    def inject(self, rows):
        """
        ## 断片を、指示された行・列のセルにネストして入れ込む

        1列目(`**…**`・`` `…` `` と HTML タグを除いたもの)が、断片の `term` と完全一致する行を探す。
        元のセルが `-` または空なら、断片だけにする。`rows` 自体は書き換えない(コピーを返す)。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `rows` | `list[tuple[int, list[str], list[str]]]` | `parse` の結果 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 行リスト | `list[tuple[int, list[str], list[str]]]` | `rows` と同じ形。指示された行のセルだけ断片入り |

        | 設定する属性 | 型 | 説明 |
        |---|---|---|
        | `self.nested` | `int` | 入れ込んだ断片の数 |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | 断片の `term` にマッチする行が、0件または2件以上(誤字・曖昧さの検出) |
        """
        out = [(no, c if isinstance(c, RefRow) else list(c), p) for no, c, p in rows]
        frags = self.load_fragments()
        for f in frags:
            hit = [r for r in out if self.plain(self.md_inline(r[1][0])) == f["term"]]
            if len(hit) != 1:
                raise ValueError(
                    f"{f['where']}: {f['term']!r} にマッチする行が {len(hit)} 件あります(1件だけにしてください)")
            cells, i = hit[0][1], self.columns.index(f["col"])
            box = f'<div class="{self.frag_class}">{f["html"]}</div>'
            if cells[i] in ("-", ""):
                cells[i] = box
            else:
                cells[i] = cells[i] + "\n" + box if f["at"] == "end" else box + "\n" + cells[i]
        self.nested = len(frags)
        return out

    def listbox_of(self, no, cells):
        """
        ## 行のセルから、リストボックスに入れる項目を取り出す

        `set_listbox` で渡した列のセルを、列の順に見る。セルが `-` または空なら、その列では何も追加しない。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `no` | `int` | Markdown の行番号(エラーメッセージ用) |
        | `cells` | `list[str]` | 列数ぶんのセル |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 項目のリスト | `list[str]` | 表示用の文字列(`` `…` ``・`**…**` を外したもの)。同じ文字列は1つにまとめる。なければ空リスト |

        | 例外 | 条件 |
        |---|---|
        | `ValueError` | 項目が、特徴のタグ名と同じ、または `|` を含む |
        """
        items = []
        for i in self.listbox_idx:
            text = self.plain(self.md_inline(cells[i]))
            if text in ("", "-"):
                continue
            if "|" in text or text in self.feature:
                raise ValueError(
                    f"{self.plain(self.md_inline(cells[0]))}({os.path.basename(self.src)} {no}行目): "
                    f"列 {self.columns[i]!r} の {text!r} は、リストボックスの項目にできません"
                    f"(特徴のタグ名と同じ、または | を含む)")
            if text not in items:
                items.append(text)
        return items

    @staticmethod
    def listbox_key(name):
        """
        ## リストボックスの項目を並べるときの、並べ替えのキーを返す

        先頭の1文字で、記号・数字(0)→ 英字(1)→ 日本語などの英字以外の文字(2)の順に分ける。
        同じ分類の中は、大文字・小文字を区別せず、文字コード順に並べる。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `name` | `str` | 項目の文字列 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | キー | `tuple` | `sorted` / `list.sort` の `key` に渡す値 |
        """
        c = name[:1]
        kind = 1 if ("a" <= c.lower() <= "z") else (0 if c.isascii() else 2)
        return (kind, name.casefold(), name)

    def listbox_html(self, items):
        """
        ## 上部のリストボックス(`<select>`)を作る

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `items` | `list[list[str]]` | 行ごとの項目(`listbox_of` の結果を行の順に並べたもの) |

        | `<option>` | 内容 |
        |---|---|
        | 先頭 | 「指定なし」(`value` は空。選ぶと絞り込みを解除する) |
        | それ以降 | 項目の文字列(`value` も同じ。JavaScript が、これをタグ名として使う)。記号 → アルファベット → 日本語の順(`listbox_key`)で、重複なし |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | `<select>` を含むブロック。項目が1つもなければ空文字列 |
        """
        names = list(dict.fromkeys(x for row in items for x in row))
        names.sort(key=self.listbox_key)   # 記号 → アルファベット → 日本語など
        if not names:
            return ""
        esc = html.escape
        opts = "\n".join(f'                <option value="{esc(n)}">{esc(n)}</option>' for n in names)
        sid = f"{self.app_id}-listbox"
        return (
            f"""\
<div class="pt-3 d-flex flex-wrap gap-2 align-items-center mb-1">
            <label for="{sid}" class="me-1">{esc("・".join(self.listbox_cols))}</label>
            <select id="{sid}" class="form-select form-select-sm w-auto">
                <option value="">指定なし</option>
{opts}
            </select>
        </div>
        """
        )

    def row_html(self, cells, tags, extra=(), group=None):
        """
        ## 1行分の `<tr>` を作る

        | 引数 | 型 | 既定値 | 説明 |
        |---|---|---|---|
        | `cells` | `list[str]` | (なし) | 列数ぶんのセル(`タグ` 列は `tags` に反映済みなので使わない)。`RefRow` なら、1列目以外を結合した1つのセルにする |
        | `tags` | `list[str]` | (なし) | この行のタグ(分類+特徴)。バッジになり、`data-tags` にも入る |
        | `extra` | `list[str]` | `()` | バッジにしないタグ(リストボックスの項目)。`data-tags` にだけ入る |
        | `group` | `dict[int, dict]` または `None` | `None` | セル結合の指示(`groups_of` の1行ぶん。列の位置 → 指示)。`None` や空なら結合しない |

        | セル結合 | 内容 |
        |---|---|
        | グループの先頭の行 | 結合する列のセルに、`rowspan`(行数)と `data-merge`(グループ名)を付ける |
        | 2行目以降 | 結合する列のセルを出さない |
        | 結合する行すべて | `tr` に `data-group`(グループ名。複数あれば空白区切り)を付ける。絞り込みで行が隠れたとき、`template.js` が結合し直す |
        | 結合する行のセルすべて | `data-col`(`shown` の結果の中での列の位置)を付ける。`template.js` が、移したセルを元の列の位置に戻すのに使う |

        | バッジの色 | 対象 |
        |---|---|
        | `text-bg-success`(緑) | 用語タグ(`self.terms` にある名前) |
        | `text-bg-secondary`(灰) | それ以外(見出しの分類・特徴) |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | `<tr>…</tr>` |
        """
        esc = html.escape
        fix = lambda s: s if s not in ("-", "") else '<span class="text-body-tertiary">—</span>'
        cell = lambda s, attr="": f"<td{attr}>{fix(self.md_inline(s))}</td>"
        shown = self.shown(cells)
        badges = "".join(
            f'<button type="button" class="tag badge text-bg-{"success" if t in self.terms else "secondary"}" data-tag="{esc(t)}">{esc(t)}</button>'
            for t in tags)
        group = {} if isinstance(cells, RefRow) else (group or {})
        ids = list(dict.fromkeys(g["id"] for g in group.values()))   # この行が属するグループ(出現順)
        attrs = f'data-tags="{esc("|".join([*tags, *extra]))}"' + (f' data-group="{" ".join(ids)}"' if ids else "")
        if isinstance(cells, RefRow):
            return (
                f"""\
                <tr {attrs}>
                    <th scope="row" class="name"><strong>{esc(shown[0])}</strong><div class="tags">{badges}</div></th>
                    <td colspan="{max(len(shown) - 1, 1)}" class="{self.app_id}-ref">{cells.html}</td>
                </tr>"""
            )
        tds = []
        for j, c in enumerate(shown):
            g = group.get(j)
            if g and not g["first"]:
                continue                                   # 結合した列は、先頭の行のセルが受け持つ
            attr = (f' rowspan="{g["span"]}" data-merge="{g["id"]}"' if g else "") + (f' data-col="{j}"' if ids else "")
            if j == 0:
                tds.append(f'<th scope="row" class="name"{attr}>{self.md_inline(c)}<div class="tags">{badges}</div></th>')
            else:
                tds.append(cell(c, attr))
        indent = "\n                    "
        return (
            f"""\
                <tr {attrs}>
                    {indent.join(tds)}
                </tr>"""
        )

    def group(self, title, names, count):
        """
        ## 上部のタグボタン群(1系統分)を作る

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `title` | `str` | 系統名(特徴) |
        | `names` | `list[str]` | タグ名の候補(表示順) |
        | `count` | `dict[str, int]` | タグ名 → 該当件数 |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | ボタンの並び。該当が1件もないタグは出さない。表示するタグがなければ空文字列 |
        """
        esc = html.escape
        btns = "".join(
            f"""\
<button type="button" class="btn btn-sm btn-outline-primary" data-tag="{esc(n)}">
                    {esc(n)} 
                    <span class="badge text-bg-light">{count[n]}</span>
                </button>
                """
            for n in names if count.get(n, 0) >= 1)
        if not btns:
            return ""
        return (
            f"""\
<div class="pt-3 d-flex flex-wrap gap-1 align-items-center mb-1">
            <div class="me-1">{title}</div>
            <div>
                {btns}
            </div>
        </div>
        """
        )

    def class_group(self, title, tree, count):
        """
        ## 上部の分類ボタン群を、木の形(入れ子・インデント)にして作る

        系統名を1行目に置き、その下に大分類ごとのブロック(`pb-4`)を縦に並べる。
        ブロックの中は、1行目が大分類のボタン(太字)、その下に、1段(`ps-3`)ずつ字下げして、下の階層を並べる。
        子が続けて末端(下の階層がない)のときは、横に並べて1行にする。下の階層があるものは、そのボタンの下に字下げして続ける。
        大分類・分類を選ぶと、その下の行もすべて残る(経路の全要素がタグのため)。

        | ボタンの色 | 対象 |
        |---|---|
        | `btn-outline-primary`(青) | 見出しの分類 |
        | `btn-outline-success`(緑) | 用語タグ(`self.terms` にある名前)。行のバッジと同じ色 |

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `title` | `str` | 系統名(分類) |
        | `tree` | `dict[str, dict]` | 分類の木(`class_tree` の結果) |
        | `count` | `dict[str, int]` | タグ名 → 該当件数(表のない見出しで、どの行も使っていないタグは `0` 件として表示する) |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | 系統名 + 大分類ごとのブロック。木が空なら空文字列 |
        """
        esc = html.escape

        def btn(t, top=False):
            kind = "success" if t in self.terms else "primary"
            return (
                f'<button type="button" class="btn btn-sm btn-outline-{kind}{" fw-bold" if top else ""}" data-tag="{esc(t)}">'
                f'{esc(t)} <span class="badge text-bg-light">{count.get(t, 0)}</span></button>'
            )

        def line(btns):
            return f'<div class="d-flex flex-wrap gap-1 pb-1">{" ".join(btns)}</div>'

        def children(sub):
            out, leaves = [], []
            for t, s in sub.items():
                if not s:                      # 末端は、続くものと1行にまとめる
                    leaves.append(btn(t))
                    continue
                if leaves:
                    out.append(line(leaves))
                    leaves = []
                out.append(f'<div>{btn(t)}\n{children(s)}</div>')
            if leaves:
                out.append(line(leaves))
            return f'<div class="ps-3 pt-1">{"".join(out)}</div>' if out else ""

        blocks = "".join(
            f"""\
                <div class="pb-4">
                    {btn(top, True)}
                    {children(sub)}
                </div>
"""
            for top, sub in tree.items())
        if not blocks:
            return ""
        return (
            f"""\
<div class="pt-3">
            <div class="me-1">{title}</div>
            <div>
                {blocks.strip()}
            </div>
        </div>
        """
        )

    def fill(self, text, values=None):
        """
        ## テンプレートのプレースホルダを、1回の置換でまとめて置き換える

        1回で置き換えるので、置換後の文字列(Markdown の内容など)に `__ROWS__` などがあっても、置き換えない。

        | 引数 | 型 | 説明 |
        |---|---|---|
        | `text` | `str` | テンプレート |
        | `values` | `dict[str, str]` または `None` | プレースホルダ名(`__` なし) → 置換先。`ID` は常に `self.app_id` |

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | 文字列 | `str` | 置換後。`values` にない `__XXX__` はそのまま残す |
        """
        vals = {"ID": self.app_id, **(values or {})}
        return re.sub(r"__([A-Z]+)__", lambda m: vals.get(m.group(1), m.group(0)), text)

    def build(self):
        """
        ## HTML 全体を組み立てる

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | テンプレートのプレースホルダを置換したもの(改行は CRLF にそろえる) |

        テンプレートの `__TITLE__` は、最初の `#` の見出し(なければ ID)に置き換える。
        行数は `self.rows` に、タグごとの件数は `self.count` に、分類の木(入れ子)は `self.tree` に、
        警告は `self.warnings` に入る。
        """
        rows = self.parse()
        tree = self.class_tree(self.heads)  # 表のない見出し・用語タグもタグにする
        tags, boxes, self.warnings = [], [], []
        self.warnings += [f"リストボックスの列 {c!r} は、どの表にもありません(列名の誤字では?)"
                          for c in self.listbox_cols if c not in self.listbox_seen]
        for no, c, path in rows:
            self.check_clean(no, c)
            cat, feat = self.tags_of(no, c, path)
            self.warnings += self.check_tags(no, c, feat)
            tags.append(cat + feat)
            boxes.append(self.listbox_of(no, c))    # `-` と空は入らない
        count = {}
        for ts in tags:
            for t in ts:
                count[t] = count.get(t, 0) + 1
        rows = self.inject(rows)  # 検査のあとで入れ込む(断片は検査の対象外)
        groups = self.groups_of(rows)   # 同じ名前の続く行のセル結合(`merge_same`)
        body = [self.row_html(c, ts, bx, g) for (_, c, _), ts, bx, g in zip(rows, tags, boxes, groups)]
        self.rows, self.count, self.tree = len(body), count, tree
        filters = (
            self.class_group(self.groups[0], tree, count)
            + self.group(self.groups[1], list(self.feature), count)
        )
        shown = self.shown(self.columns)
        vals = {
            "TITLE": html.escape(self.title or self.app_id),
            "NAME": html.escape(shown[0]),
            "HEAD": "".join(f"<th>{html.escape(c)}</th>" for c in shown[1:]),
            "LISTBOX": self.listbox_html(boxes),
            "FILTERS": filters,
            "ROWS": "\n".join(body),
        }
        vals.update({ph: self.note_html(t) for t, ph in self.notes.items()})   # 注釈(`add_note`)
        left = sorted(set(re.findall(r"__([A-Z]+)__", self.template)) - set(vals) - {"ID"})
        self.warnings += [f"テンプレートの __{x}__ に対応する内容がありません(add_note で設定してください)" for x in left]
        out = self.code_blocks(self.fill(self.template, vals))   # `<pre><code>` に `class="language-xxx"`(`set_code_lang`)
        return re.sub(r"\r?\n", "\r\n", out)

    def save_html(self):
        """
        ## HTML の断片を `self.out` に書き出す

        `build` が集めた警告(`check_tags`)があれば、標準エラーに `WARN` 付きで表示する。

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | パス | `str` | 書き出したファイルのパス |
        """
        out = self.build()
        self._write(self.out, out)
        print(self.rows, "rows,", self.nested, "nested,", len(out), "bytes ->", self.out)
        for w in self.warnings:
            print("WARN", w, file=sys.stderr)
        return self.out

    def save_css(self):
        """
        ## CSS を `self.out_css` に書き出す(`__ID__` は ID に置き換える)

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | パス | `str` | 書き出したファイルのパス |
        """
        self._write(self.out_css, self.fill(self.css_text))
        print("css ->", self.out_css)
        return self.out_css

    def save_js(self):
        """
        ## JavaScript を `self.out_js` に書き出す(`__ID__` は ID に置き換える)

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | パス | `str` | 書き出したファイルのパス |
        """
        self._write(self.out_js, self.fill(self.js_text))
        print("js ->", self.out_js)
        return self.out_js

    def save(self):
        """
        ## HTML・CSS・JavaScript の3ファイルをまとめて書き出す

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | パスのリスト | `list[str]` | HTML・CSS・JavaScript の順 |
        """
        return [self.save_html(), self.save_css(), self.save_js()]

    # 確認用ページに入れる highlight.js(`set_code_lang` を呼んだときだけ)。言語定義は、VBA 以外なら標準の言語を使う
    HLJS_CORE = "https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.9.0/build"
    HLJS_VBA = "https://unpkg.com/highlightjs-vba/dist/vba.min.js"

    def highlight_head(self):
        """
        ## 確認用ページの `<head>` に入れる、highlight.js の読み込みと起動を返す

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | HTML | `str` | `set_code_lang` を呼んでいなければ `""`。呼んでいれば、テーマ CSS・本体・VBA の言語定義(`defer`)と、読み込み後の `hljs.highlightAll()` |
        """
        if not self.code_lang:
            return ""
        lang_js = f'\n<script defer src="{self.HLJS_VBA}"></script>' if self.code_lang == "vba" else ""
        return (f'<link href="{self.HLJS_CORE}/styles/github.min.css" rel="stylesheet">\n'
                f'<script defer src="{self.HLJS_CORE}/highlight.min.js"></script>{lang_js}\n'
                "<script>document.addEventListener('DOMContentLoaded', () => hljs.highlightAll());</script>")

    def save_preview(self):
        """
        ## 確認用ページ(Bootstrap CDN + CSS + JS + MathJax CDN 込み)を書き出す

        貼り付け先のページがなくても、ブラウザで開くだけで動作を確認できる。
        `self.out` の拡張子の前に `-preview` を付けたファイルに書き出す。

        | 戻り値 | 型 | 説明 |
        |---|---|---|
        | パス | `str` | 書き出したファイルのパス |
        """
        path = f"""{os.path.splitext(self.out)[0]}-preview.html"""
        body = self.build()
        page = self.prev.replace("__FRAGMENT__", "\0")
        page = self.fill(page, {
            "TITLE": html.escape(self.title or self.app_id),
            "CSS": os.path.basename(self.out_css),
            "JS": os.path.basename(self.out_js),
            "HIGHLIGHT": self.highlight_head(),
        })
        with open(path, "w", encoding="utf-8") as f:
            f.write(page.replace("\0", body))
        print("preview ->", path)
        return path


if __name__ == "__main__":
    # ## 変換の設定
    #
    # | 設定 | 内容 |
    # |---|---|
    # | `clean_ng` | 残っていてはいけない文字列。句点(`。`)を禁止して、見つけたらエラーにする |
    # | `features` | `タグ` 列に書ける特徴タグ。上部のボタンと行のバッジは、この順に並ぶ |
    # | `feature_check` | 特徴タグが、他の列の内容と食い違っていないかの確認規則(食い違いは `WARN` で表示) |
    # | `get_column` | 表の列。`タグ` 列は表に出さず、バッジと上部のボタンになる。同じ列名(`説明`)が2つあってもよい |
    # | `set_listbox` | 表に出さず、上部のリストボックスの項目になる列。名前(`Dim` `For` `Range.Find` など)を1行に1つ書く |
    #
    # | 特徴タグ | 付ける行 | 確認する列 |
    # |---|---|---|
    # | `省略可能な引数` | 引数に `[ ]` で囲んだ省略可能なものがある | `関数など` `メソッド`(`(` か `,` の直後に `[`) |
    # | `可変長引数` | 引数の最後が `...` | `関数など` `メソッド`(`,` の直後に `...`) |
    # | `ブロック構文` | `End ...` `Next` `Loop` `Wend` で閉じる構文 | `関数など` |
    # | `プロパティ` | メソッドではなくプロパティ | (確認なし。手で付ける) |
    conv = TableMD2HTML(
        clean_ng="。",   # 句点は使わない(文の区切りは <br>・コード内のコメントは言い換え)。残っていたらエラー
        features=("省略可能な引数", "可変長引数", "ブロック構文", "プロパティ"),
        feature_check={
            "省略可能な引数": (("関数など", "メソッド"), r"[(,]\s*\["),
            "可変長引数": (("関数など", "メソッド"), r",\s*\.\.\."),
            "ブロック構文": (
                ("関数など",),
                r"\bEnd (?:Sub|Function|Type|Enum|If|Select|With)\b|\bNext\s+\w|\bLoop\b|\bWend\b",
            ),
        },
    )   # このフォルダの .md を自動で読み込む(1つだけある前提)
    conv.get_column(["関数など", "説明", "メソッド", "説明", "使用例", "タグ"])
    conv.set_listbox(["リストボックス"])                        # 表の列としては出さず、上部のリストボックスにする
    conv.add_note("VBAの説明", "ABOUT", show_title=False)       # `## VBAの説明` の下を、template.html の __ABOUT__ に注釈として入れる
    conv.add_note("凡例", "TYPES")                              # `## 凡例` の下を、template.html の __TYPES__ に注釈として入れる
    conv.merge_same(2)                                          # 1列目が同じ行が続くとき、「関数など」「説明」をセル結合(メソッド以降は分ける)
    conv.merge_ditto(["使用例"])                                 # 「使用例」のセルが `〃` の行は、上の行の使用例とセル結合する(例: ie.Navigate〜ie.Visible)
    conv.allow_other_tables()                                   # 列構成の違う表(データ型・優先順位)は、見出しごとに1行にまとめる
    conv.set_code_lang("vba")                                   # コードブロックを `<pre><code class="language-vba">` にする(highlight.js + highlightjs-vba 用)
    conv.save()

    if "y" in input("プレビュー？[y/n] : "):
        conv.save_preview()
