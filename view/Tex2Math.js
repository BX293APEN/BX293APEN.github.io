/**
 * # Tex2Math
 *
 * LaTeX 構文を数式に変換するラッパークラス。
 * 数式変換エンジンには `tex.js` (MathJax 4 `tex-chtml` ビルド) を使う。
 * 変換する範囲は、コンストラクタの第1引数で **ページ全体** か **特定のクラスの要素だけ** かを選べる。
 *
 * ## 変換範囲の選び方
 *
 * | 第1引数 | 変換範囲 | 用途 |
 * | --- | --- | --- |
 * | `document` | ページ全体 | 従来の `tex.js` と同じ動作にしたい場合 |
 * | `"クラス名"` | そのクラスを持つ要素の内側のみ | 想定外の箇所を変換させたくない場合 |
 *
 * ## 使い方
 *
 * ```html
 * <script src="Tex2Math.js"></script>
 * <script>
 *     new Tex2Math("texClass");   // texClass の内側だけ変換
 *     // new Tex2Math(document);  // ページ全体を変換
 * </script>
 *
 * <p class="texClass">質量とエネルギーの関係は \( E = mc^2 \) です。</p>
 * <p>ここの \( E = mc^2 \) は変換されません。</p>
 * ```
 *
 * `tex.js` が別の場所にある場合は、第2引数で指定する。
 *
 * ```js
 * new Tex2Math("texClass", "/assets/js/tex.js");
 * ```
 *
 * ## 対応している区切り文字 (MathJax の標準設定)
 *
 * | 種別 | 書き方 |
 * | --- | --- |
 * | インライン数式 | `\( ... \)` |
 * | ディスプレイ数式 | `$$ ... $$` または `\[ ... \]` |
 *
 * `$ ... $` はインライン数式として扱われない (MathJax の標準動作)。
 *
 * ## ID の重複について
 *
 * 出力形式は CHTML (HTML + CSS) であり、SVG のようにグリフ定義の `id` を
 * ページに出力しないため、ID が重複する問題は起きない。
 * そのため連番 ID の自前管理は不要。
 *
 * ## 公開メンバ
 *
 * | メンバ | 種別 | 型 | 説明 |
 * | --- | --- | --- | --- |
 * | `target` | プロパティ | `HTMLElement \| string` | MathJax に渡す変換範囲。`document` なら `<body>`、クラス名なら CSS セレクタ (例: `.texClass`) |
 * | `src` | プロパティ | `string` | 読み込む `tex.js` の場所 |
 * | `ready` | プロパティ | `Promise<void>` | 最初の変換が完了すると解決される |
 * | `typeset()` | メソッド | `Promise<void>` | 変換範囲を再変換する |
 * | `Tex2Math.load_script()` | 静的メソッド | `Promise<void>` | MathJax を設定して読み込む。全インスタンスで1回だけ実行される |
 */
class Tex2Math {
    /**
     * ## 内部状態
     *
     * | 名前 | 型 | 説明 |
     * | --- | --- | --- |
     * | `#loader` | `Promise<void> \| null` | MathJax の読み込み状態。全インスタンスで共有する |
     * | `#baseUrl` | `string` | この `Tex2Math.js` の URL。`tex.js` の既定の場所の基準になる |
     */
    static #loader = null;
    static #baseUrl = document.currentScript?.src ?? location.href;

    /**
     * `tex.js` の既定の場所 (`Tex2Math.js` と同じ場所の `tex.js`)。
     * `TexText2Math` など、同じファイル内の他のクラスが参照する。
     */
    static get default_src() {
        return new URL("tex.js", Tex2Math.#baseUrl).href;
    }

    /**
     * ## コンストラクタ
     *
     * ### 引数
     *
     * | 引数 | 型 | 必須 | 既定値 | 説明 |
     * | --- | --- | --- | --- | --- |
     * | `target` | `Document \| string` | ○ | - | `document` でページ全体、文字列でそのクラス名の要素を変換する。クラス名は1つだけ指定し、`.` は付けない |
     * | `src` | `string` | - | `Tex2Math.js` と同じ場所の `tex.js` | `tex.js` の場所 (URL またはパス) |
     *
     * ### 例外
     *
     * | 例外 | 発生条件 |
     * | --- | --- |
     * | `TypeError` | `target` が `document` でも、空白を含まない空でない文字列でもない |
     *
     * @param {Document | string} target 変換範囲
     * @param {string} [src] `tex.js` の場所
     */
    constructor(target, src = new URL("tex.js", Tex2Math.#baseUrl).href) {
        if (target === document) {
            this.target = document.body;
        } else if (typeof target === "string" && target !== "" && !/\s/.test(target)) {
            this.target = "." + CSS.escape(target);
        } else {
            throw new TypeError("Tex2Math: 第1引数には document か、空白を含まないクラス名を指定してください");
        }

        this.src = src;
        this.ready = this.typeset();
    }

    /**
     * ## 変換範囲を数式に変換する
     *
     * MathJax が未読み込みなら読み込みを待ってから、`target` の内側を変換する。
     * 後から動的に追加した要素を変換したい場合は、このメソッドを再度呼ぶ。
     *
     * ### 戻り値
     *
     * | 型 | 説明 |
     * | --- | --- |
     * | `Promise<void>` | 変換が完了すると解決される。読み込みに失敗すると reject される |
     *
     * @returns {Promise<void>}
     */
    async typeset() {
        await Tex2Math.load_script(this.src);
        await window.MathJax.typesetPromise([this.target]);
    }

    /**
     * ## MathJax を設定して読み込む
     *
     * 次の順で処理する。読み込みは全インスタンスで1回だけで、2回目以降は同じ `Promise` を返す。
     *
     * | 順 | 処理 | 理由 |
     * | --- | --- | --- |
     * | 1 | すでに MathJax が動いていれば何もしない | 二重読み込みを避けるため |
     * | 2 | `localStorage` に保存された MathJax のメニュー設定から、問題になる項目を取り除く | 保存設定は優先されるため、別ページで保存した設定 (`SVG` 出力、キーボード探索など) で、置いていないファイル (`output/svg.js`、`a11y/sre.js` など) を読み込もうとするのを防ぐため |
     * | 3 | `window.MathJax` に「自動変換オフ」の設定と、起動直前の処理 (`startup.ready`) を入れる | `tex.js` は読み込み直後にページ全体を変換してしまうため。起動直前の処理では、MathJax 4 系のときだけ a11y 系の機能を無効にする (版によって設定項目が違うため、版が分かる起動直前に行う) |
     * | 4 | `<script>` を `<body>` に追加して読み込む | - |
     * | 5 | MathJax の起動完了まで待つ | 起動前に変換を呼ぶと失敗するため |
     *
     * ### 引数
     *
     * | 引数 | 型 | 説明 |
     * | --- | --- | --- |
     * | `src` | `string` | `tex.js` の場所 |
     *
     * ### 戻り値
     *
     * | 型 | 説明 |
     * | --- | --- |
     * | `Promise<void>` | MathJax の起動が完了すると解決され、読み込みに失敗すると `Error` で reject される |
     *
     * @param {string} src
     * @returns {Promise<void>}
     */
    static load_script(src) {
        if (Tex2Math.#loader) {
            return Tex2Math.#loader;
        }

        const existing = window.MathJax;
        if (existing?.typesetPromise) {
            Tex2Math.#loader = Promise.resolve();
            return Tex2Math.#loader;
        }

        // 保存済みのメニュー設定は、コードでの設定より優先されてしまうので先に整える
        Tex2Math.#clean_menu_storage();

        // ページ側で用意された MathJax の設定は残し、自動変換だけを無効にする。
        // a11y 系の機能を無効にする設定は、MathJax の版によって項目名が違い、
        // 存在しない項目を書くと警告が出る。版は読み込んでみないと分からないので、
        // 起動の直前 (`startup.ready`) に版を調べて、必要なときだけ設定する。
        const page_ready = existing?.startup?.ready;
        window.MathJax = {
            ...existing,
            startup: {
                ...existing?.startup,
                typeset: false,
                ready: () => {
                    Tex2Math.#disable_a11y();
                    (page_ready ?? (() => window.MathJax.startup.defaultReady()))();
                },
            },
        };

        Tex2Math.#loader = new Promise(
            (resolve, reject) => {
                const script = document.createElement("script");
                script.src = src;
                script.onload = () => {
                    console.log(`[Load] [Success] ${src}`);
                    resolve(window.MathJax.startup.promise); // 起動完了を待って通知
                };
                script.onerror = () => {
                    Tex2Math.#loader = null; // 次の呼び出しで再試行できるようにする
                    reject(new Error(`[Load] [Fail] ${src}`));
                };
                document.body.appendChild(script);
            }
        );

        return Tex2Math.#loader;
    }

    /**
     * ## MathJax 4 系のとき、a11y 系の機能を無効にする
     *
     * MathJax 4 は、既定で音声読み上げ・点字・数式の意味解析を有効にしており、
     * 音声読み上げ用のファイル (`sre/` フォルダ) を追加で読み込む。
     * `tex.js` だけを配置した環境では読み込みに失敗するので、メニュー設定の側で無効にする。
     * 項目名は MathJax の版によって違うため、4 系のときだけ設定する。
     *
     * | 設定項目 | 値 | 無効にする機能 |
     * | --- | --- | --- |
     * | `enrich` | `false` | 数式の意味解析 (他の 3 つの前提) |
     * | `speech` | `false` | 音声読み上げ |
     * | `braille` | `false` | 点字 |
     * | `collapsible` | `false` | 数式の折りたたみ |
     *
     * ページ側で `options.menuOptions.settings` に同じ項目を指定していれば、そちらを優先する。
     * 呼ばれるのは `startup.ready` の中で、MathJax の文書が作られる前でなければならない。
     */
    static #disable_a11y() {
        const mj = window.MathJax;
        if (parseInt(mj.version, 10) < 4) {
            return;
        }
        const options = mj.config.options ?? {};
        mj.config.options = {
            ...options,
            menuOptions: {
                ...options.menuOptions,
                settings: {
                    enrich:      false,
                    speech:      false,
                    braille:     false,
                    collapsible: false,
                    ...options.menuOptions?.settings,
                },
            },
        };
    }

    /**
     * ## 保存済みの MathJax メニュー設定から、問題になる項目を取り除く
     *
     * MathJax は、右クリックメニューで変えた設定を `localStorage` に保存する。
     * 保存された設定はコードでの指定より優先されるため、同じドメイン (例: `xxx.github.io`) の別ページで
     * 保存された設定が影響して、デプロイ先に置いていないファイルを読み込もうとして失敗することがある。
     * そこで、次の項目だけを保存設定から取り除く。他の項目 (拡大率など) は残す。
     *
     * | 取り除く項目 | 取り除く理由 | 主な版 |
     * | --- | --- | --- |
     * | `renderer` | `SVG` が保存されていると `output/svg.js` を読み込もうとするため | 3 / 4 |
     * | `explorer` | `a11y/explorer.js` と `a11y/sre.js` を読み込むため | 3 / 4 |
     * | `semantics` | MathML の入力 (`input/mml.js`) を読み込むため | 3 / 4 |
     * | `collapsible` | 数式の折りたたみ (`a11y/complexity.js` など) を読み込むため | 3 / 4 |
     * | `enrich` | `a11y/semantic-enrich.js` と `a11y/sre.js` を読み込むため | 4 |
     * | `speech` | 音声読み上げ (`a11y/speech.js`) を読み込むため | 4 |
     * | `braille` | 点字 (`a11y/speech.js`) を読み込むため | 4 |
     *
     * 保存設定が壊れていて読めない場合は、保存設定ごと削除する。
     * `localStorage` が使えない環境では何もしない。
     */
    static #clean_menu_storage() {
        const key = "MathJax-Menu-Settings";
        try {
            const raw = localStorage.getItem(key);
            if (!raw) {
                return;
            }
            const stored = JSON.parse(raw);
            for (const name of ["renderer", "explorer", "semantics", "enrich", "speech", "braille", "collapsible"]) {
                delete stored[name];
            }
            if (Object.keys(stored).length) {
                localStorage.setItem(key, JSON.stringify(stored));
            } else {
                localStorage.removeItem(key);
            }
        } catch {
            try {
                localStorage.removeItem(key);
            } catch {
                // localStorage が使えない環境では何もしない
            }
        }
    }
}


// new Tex2Math(document, "/view/tex.js"); // 従来どおりページ全体を変換する場合
// new Tex2Math("texClass", "/view/tex.js"); // tex.js の場所を指定する場合


/**
 * # TexText2Math
 *
 * テキストエリアに書いた Tex 文字列を、数式に変換して表示するクラス。
 * `createUML.js` の `MermaidUML` に相当する、Tex 版のクラス。
 * 表示には `Tex2Math` の仕組み (MathJax 4 `tex-chtml`) をそのまま使う。
 *
 * ## コンストラクタ引数 (オブジェクト)
 *
 * | 引数 | 型 | 既定値 | 説明 |
 * | --- | --- | --- | --- |
 * | `texPlace` | `string` | (必須) | 変換結果を表示する要素の ID |
 * | `texSource` | `string` | (必須) | Tex 文字列を入力する `<textarea>` の ID |
 * | `src` | `string` | `Tex2Math.js` と同じ場所の `tex.js` | `tex.js` の場所 |
 * | `live` | `boolean` | `true` | `true` なら入力のたびに自動で変換する |
 * | `delay` | `number` | `300` | `live` のとき、入力が止まってから変換するまでの待ち時間 (ms) |
 * | `save` | `boolean` | `true` | `true` なら数式を左クリックしたとき PNG として保存する |
 * | `scale` | `number` | `2` | PNG の解像度の倍率。大きいほど高精細で、ファイルも大きくなる |
 * | `background` | `string` | `"transparent"` | PNG の背景色 (CSS の色)。既定は透過 PNG。白背景にしたい場合は `"#ffffff"` を指定する |
 * | `foreground` | `string` | `"#000000"` | PNG の文字色 (CSS の色)。画面上の表示色とは無関係に、PNG ではこの色になる |
 * | `fileName` | `string` | `"default"` | 保存するファイル名の先頭部分。`"default"` のときは日時 (`yyyymmddHHMMSS.png`)、それ以外は `{fileName}-1.png` のように数式の順番が付く |
 *
 * ## 変換のタイミング
 *
 * | 操作 | 動作 |
 * | --- | --- |
 * | 入力 (`live: true` のとき) | `delay` ミリ秒後に変換する |
 * | `Ctrl + Enter` / `Cmd + Enter` | すぐに変換する (`Enter` 単独は改行のまま) |
 * | `draw()` を呼ぶ | すぐに変換する |
 *
 * ## 書き方 (MathJax の標準)
 *
 * | 種別 | 書き方 |
 * | --- | --- |
 * | インライン数式 | `\( ... \)` |
 * | ディスプレイ数式 | `$$ ... $$` または `\[ ... \]` |
 * | 環境 (ディスプレイ数式) | `\begin{equation} ... \end{equation}` など。区切り文字は不要 |
 *
 * 上のどれにも当てはまらない部分は、ただの文字として表示される。
 * 改行は表示にも反映される (`white-space: pre-wrap`)。
 *
 * ## PNG 保存 (`save: true` のとき)
 *
 * 表示された数式を **左クリック** すると、その数式だけを PNG として保存する。
 * 数式にマウスを乗せるとカーソルが指の形になり、ツールチップが出る。
 *
 * | 項目 | 内容 |
 * | --- | --- |
 * | 保存範囲 | クリックした数式 1 つ (周囲に 8px の余白を付ける) |
 * | 保存名 | `fileName` が `"default"` のとき `yyyymmddHHMMSS.png` (例: `20261221191930.png`)。それ以外は `{fileName}-{表示先での数式の順番}.png` (例: `equation-2.png`) |
 * | 文字列の選択中 | 選択範囲があるときはクリックしても保存しない |
 *
 * ### 保存名の決まり方
 *
 * | `fileName` | 保存名 | 例 |
 * | --- | --- | --- |
 * | `"default"` (既定) | クリックした時点のローカル日時 `yyyymmddHHMMSS.png` | `20261221191930.png` |
 * | それ以外 | `{fileName}-{数式の順番}.png` | `equation-2.png` |
 *
 * 日時の各部分は次のとおり。すべて 0 埋めした固定桁で、ローカル時刻を使う。
 *
 * | 記号 | 意味 | 桁数 |
 * | --- | --- | --- |
 * | `yyyy` | 年 | 4 |
 * | `mm` | 月 | 2 |
 * | `dd` | 日 | 2 |
 * | `HH` | 時 (24 時間表記) | 2 |
 * | `MM` | 分 | 2 |
 * | `SS` | 秒 | 2 |
 *
 * 同じ秒の間に複数の数式を保存すると、同名になる。その場合はブラウザが `(1)` などを付けて区別する。
 *
 * ### 変換の仕組み
 *
 * 出力形式が CHTML (HTML + CSS) なので、そのままでは画像にできない。次の順で PNG にする。
 *
 * | 順 | 処理 | 理由 |
 * | --- | --- | --- |
 * | 1 | クリックした `mjx-container` を複製する | 画面の表示を壊さないため |
 * | 2 | MathJax の CSS を集め、使うフォントを `data:` URL に埋め込む | SVG 画像の中からは外部ファイルを読めないため。取得したフォントは再利用する |
 * | 3 | SVG の `<foreignObject>` に HTML ごと入れる | HTML を画像として扱うため |
 * | 4 | `<canvas>` に `scale` 倍で描いて PNG にする | 高精細にするため |
 *
 * ### 注意
 *
 * | 注意点 | 内容 |
 * | --- | --- |
 * | フォントの取得元 | `tex.js` と別のドメインにフォントがある場合は、CORS の許可が必要 |
 * | Safari | `<foreignObject>` を描いた `<canvas>` が保存できないことがある。Chrome / Edge / Firefox で動作 |
 *
 * ## メンバ変数
 *
 * | 名前 | 型 | 説明 |
 * | --- | --- | --- |
 * | `place` | `HTMLElement` | 変換結果の表示先 |
 * | `source` | `HTMLTextAreaElement` | Tex 文字列の入力欄 |
 * | `src` | `string` | `tex.js` の場所 |
 * | `delay` | `number` | `live` の待ち時間 (ms) |
 * | `save` | `boolean` | クリックで PNG 保存するか |
 * | `scale` | `number` | PNG の解像度の倍率 |
 * | `background` | `string` | PNG の背景色 |
 * | `foreground` | `string` | PNG の文字色 |
 * | `fileName` | `string` | 保存するファイル名の先頭部分 |
 * | `ready` | `Promise<void>` | 最初の変換が完了すると解決される |
 *
 * ## メソッド
 *
 * | 名前 | 引数 | 戻り値 | 説明 |
 * | --- | --- | --- | --- |
 * | `draw()` | なし | `Promise<void>` | 入力欄の内容を数式に変換して表示する。連続で呼んでも順番に処理される |
 *
 * ## 補足
 *
 * 入力は `textContent` で表示先に入れるため、`<script>` などを書いても HTML としては解釈されない。
 *
 * ## 使用例
 *
 * ```html
 * <textarea id="texSource">\( E = mc^2 \)</textarea>
 * <div id="texPlace"></div>
 * <script src="Tex2Math.js"></script>
 * <script>
 *     new TexText2Math({ texPlace: "texPlace", texSource: "texSource" });
 * </script>
 * ```
 */
class TexText2Math {
    /**
     * ## 内部状態
     *
     * | 名前 | 型 | 説明 |
     * | --- | --- | --- |
     * | `#queue` | `Promise<void>` | 変換の待ち行列。変換が重ならないよう、前の変換が終わってから次を始める |
     * | `#timer` | `number \| null` | `live` の待ち時間のタイマー ID |
     * | `#fontCache` | `Map<string, Promise<string \| null>>` | フォントの URL ごとの `data:` URL。PNG 保存のたびに取得し直さないための入れ物。取得に失敗したものは `null` |
     * | `#DEFAULT_FILE_NAME` | `string` (静的) | `fileName` がこの値のとき、保存名を日時 (`yyyymmddHHMMSS.png`) にする |
     */
    static #DEFAULT_FILE_NAME = "default";
    #queue = Promise.resolve();
    #timer = null;
    #fontCache = new Map();

    constructor (
        {
            texPlace,
            texSource,
            src   = Tex2Math.default_src,
            live  = true,
            delay = 300,
            save       = true,
            scale      = 2,
            background = "transparent",
            foreground = "#000000",
            fileName   = "default"
        } = {}
    ){
        this.place  = document.getElementById(texPlace);
        this.source = document.getElementById(texSource);
        if (!this.place || !this.source) {
            throw new Error(`TexText2Math: ID "${texPlace}" または "${texSource}" の要素が見つかりません`);
        }
        this.src   = src;
        this.delay = delay;
        this.save       = save;
        this.scale      = scale;
        this.background = background;
        this.foreground = foreground;
        this.fileName   = fileName;

        // 入力欄の改行を表示にも反映する (指定済みなら上書きしない)
        this.place.style.whiteSpace = this.place.style.whiteSpace || "pre-wrap";

        this.source.addEventListener(
            "keydown", (e) => {
                if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
                    e.preventDefault();
                    clearTimeout(this.#timer);
                    this.draw();
                }
            }
        );
        if (live) {
            this.source.addEventListener(
                "input", () => {
                    clearTimeout(this.#timer);
                    this.#timer = setTimeout(() => this.draw(), this.delay);
                }
            );
        }

        // 変換のたびに中身が作り直されるので、表示先で一括して受ける (イベント委譲)
        if (save) {
            this.place.addEventListener("click", (e) => this.#saveAsPng(e));
        }

        this.ready = this.draw();
    }

    /**
     * ## 入力欄の内容を数式に変換して表示する
     *
     * 呼ばれた順に1つずつ処理する。失敗してもコンソールに出すだけで、次の変換は続けられる。
     *
     * @returns {Promise<void>}
     */
    draw() {
        this.#queue = this.#queue
            .then(() => this.#render())
            .catch((err) => console.error("[TexText2Math] [Fail] 数式変換", err));
        return this.#queue;
    }

    async #render() {
        await Tex2Math.load_script(this.src);
        const mj = window.MathJax;
        mj.typesetClear([this.place]);              // 前回の変換結果の管理情報を捨てる
        this.place.textContent = this.source.value; // 元の Tex 文字列に戻してから変換する
        await mj.typesetPromise([this.place]);

        // クリックで保存できることを見た目で伝える
        if (this.save) {
            for (const c of this.place.querySelectorAll("mjx-container")) {
                c.style.cursor = "pointer";
                c.title = "クリックで PNG 保存";
            }
        }
    }

    /**
     * ## 保存するファイル名を決める
     *
     * `fileName` が `"default"` のときは、呼ばれた時点のローカル日時から `yyyymmddHHMMSS.png` を作る。
     * それ以外のときは `{fileName}-{index}.png` にする。
     *
     * ### 引数
     *
     * | 引数 | 型 | 説明 |
     * | --- | --- | --- |
     * | `index` | `number` | 表示先での数式の順番 (1 始まり)。`fileName` が `"default"` のときは使わない |
     *
     * ### 戻り値
     *
     * | 型 | 条件 | 例 |
     * | --- | --- | --- |
     * | `string` | `fileName` が `"default"` | `20261221191930.png` |
     * | `string` | それ以外 | `equation-2.png` |
     *
     * @param {number} index
     * @returns {string}
     */
    #buildFileName(index) {
        if (this.fileName !== TexText2Math.#DEFAULT_FILE_NAME) {
            return `${this.fileName}-${index}.png`;
        }
        const d  = new Date();
        const p2 = (n) => String(n).padStart(2, "0");
        const stamp =
            d.getFullYear() +
            p2(d.getMonth() + 1) +
            p2(d.getDate()) +
            p2(d.getHours()) +
            p2(d.getMinutes()) +
            p2(d.getSeconds());
        return `${stamp}.png`;
    }

    /**
     * ## クリックされた数式を PNG として保存する
     *
     * 表示先の中の `mjx-container` がクリックされたときだけ動く。失敗してもコンソールに出すだけ。
     *
     * ### 引数
     *
     * | 引数 | 型 | 説明 |
     * | --- | --- | --- |
     * | `e` | `MouseEvent` | `click` イベント |
     *
     * ### 戻り値
     *
     * | 型 | 説明 |
     * | --- | --- |
     * | `Promise<void>` | 保存の操作を始めると解決される |
     *
     * @param {MouseEvent} e
     * @returns {Promise<void>}
     */
    async #saveAsPng(e) {
        // 文字列を選択しているときの操作は、保存の意図ではないので無視する
        if (window.getSelection()?.isCollapsed === false) {
            return;
        }
        const container = e.target.closest?.("mjx-container");
        if (!container || !this.place.contains(container)) {
            return;
        }

        try {
            const blob  = await this.#toPng(container);
            const index = [...this.place.querySelectorAll("mjx-container")].indexOf(container) + 1;

            const a = document.createElement("a");
            a.href     = URL.createObjectURL(blob);
            a.download = this.#buildFileName(index);
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        } catch (err) {
            console.error("[TexText2Math] [Fail] PNG 保存", err);
        }
    }

    /**
     * ## 数式 1 つを PNG の `Blob` にする
     *
     * 数式を複製し、CSS とフォントを埋め込んだ SVG (`<foreignObject>`) にしてから `<canvas>` に描く。
     *
     * ### 引数
     *
     * | 引数 | 型 | 説明 |
     * | --- | --- | --- |
     * | `container` | `HTMLElement` | 変換済みの `mjx-container` |
     *
     * ### 戻り値
     *
     * | 型 | 説明 |
     * | --- | --- |
     * | `Promise<Blob>` | PNG 画像。生成に失敗すると reject される |
     *
     * @param {HTMLElement} container
     * @returns {Promise<Blob>}
     */
    async #toPng(container) {
        const pad  = 8;
        const math = container.querySelector("mjx-math") ?? container; // ディスプレイ数式の左右の空きを除くため、中身の大きさを測る
        const rect = math.getBoundingClientRect();
        const w    = Math.ceil(rect.width)  + pad * 2;
        const h    = Math.ceil(rect.height) + pad * 2;
        const cs   = getComputedStyle(container);

        const clone = container.cloneNode(true);
        clone.removeAttribute("title");
        clone.style.cssText = "margin:0;"; // ディスプレイ数式の上下の余白を除く

        const css  = await this.#collectCss(container);
        const html = new XMLSerializer().serializeToString(clone);
        const svg  =
            `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">` +
            `<foreignObject x="0" y="0" width="${w}" height="${h}">` +
            `<div xmlns="http://www.w3.org/1999/xhtml" style="display:flex;align-items:center;justify-content:center;` +
            `box-sizing:border-box;width:${w}px;height:${h}px;white-space:nowrap;color:${this.foreground};font-size:${cs.fontSize};">` +
            `<style><![CDATA[${css}]]></style>${html}` +
            `</div></foreignObject></svg>`;

        const img = new Image();
        await new Promise((resolve, reject) => {
            img.onload  = resolve;
            img.onerror = () => reject(new Error("SVG 画像の読み込みに失敗しました"));
            img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
        });

        const canvas  = document.createElement("canvas");
        canvas.width  = w * this.scale;
        canvas.height = h * this.scale;
        const ctx = canvas.getContext("2d");
        if (this.background !== "transparent") {
            ctx.fillStyle = this.background;
            ctx.fillRect(0, 0, canvas.width, canvas.height);
        }
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

        return new Promise((resolve, reject) => {
            canvas.toBlob(
                (blob) => blob ? resolve(blob) : reject(new Error("PNG の生成に失敗しました")),
                "image/png"
            );
        });
    }

    /**
     * ## 数式の表示に必要な CSS を集める
     *
     * MathJax が作ったスタイルシートから、数式に関わる規則だけを取り出す。
     * `@font-face` は、その数式で使っているフォントのものだけを取り出し、ファイルの中身を埋め込む。
     *
     * ### 引数
     *
     * | 引数 | 型 | 説明 |
     * | --- | --- | --- |
     * | `container` | `HTMLElement` | 使っているフォントを調べる数式 |
     *
     * ### 戻り値
     *
     * | 型 | 説明 |
     * | --- | --- |
     * | `Promise<string>` | 結合した CSS 文字列 |
     *
     * @param {HTMLElement} container
     * @returns {Promise<string>}
     */
    async #collectCss(container) {
        const unquote = (s) => s.trim().replace(/^["']|["']$/g, "").toLowerCase();

        // 数式の中で実際に使われているフォント名を調べる
        const families = new Set();
        for (const el of [container, ...container.querySelectorAll("*")]) {
            for (const f of getComputedStyle(el).fontFamily.split(",")) {
                families.add(unquote(f));
            }
        }

        const out = [];
        for (const sheet of document.styleSheets) {
            let rules;
            try {
                rules = sheet.cssRules;
            } catch {
                continue; // 別ドメインのスタイルシートは読めないので飛ばす
            }
            const base = sheet.href ?? document.baseURI;

            for (const rule of rules) {
                if (rule instanceof CSSFontFaceRule) {
                    if (families.has(unquote(rule.style.getPropertyValue("font-family")))) {
                        out.push(await this.#inlineFonts(rule.cssText, base));
                    }
                } else if (/mjx/i.test(rule.cssText)) {
                    out.push(rule.cssText);
                }
            }
        }
        return out.join("\n");
    }

    /**
     * ## `@font-face` のフォントファイルを `data:` URL に置き換える
     *
     * ### 引数
     *
     * | 引数 | 型 | 説明 |
     * | --- | --- | --- |
     * | `cssText` | `string` | `@font-face` の規則 |
     * | `base` | `string` | 相対 URL を解決する基準の URL |
     *
     * ### 戻り値
     *
     * | 型 | 説明 |
     * | --- | --- |
     * | `Promise<string>` | フォントを埋め込んだ規則。取得に失敗したフォントは元の URL のまま残す |
     *
     * @param {string} cssText
     * @param {string} base
     * @returns {Promise<string>}
     */
    async #inlineFonts(cssText, base) {
        const urls = new Set(
            [...cssText.matchAll(/url\(\s*(["']?)(.*?)\1\s*\)/g)]
                .map((m) => m[2])
                .filter((u) => !u.startsWith("data:"))
        );

        let result = cssText;
        await Promise.all(
            [...urls].map(
                async (u) => {
                    const abs = new URL(u, base).href;
                    if (!this.#fontCache.has(abs)) {
                        this.#fontCache.set(
                            abs,
                            fetch(abs)
                                .then((r) => r.blob())
                                .then((blob) => new Promise((resolve, reject) => {
                                    const reader = new FileReader();
                                    reader.onload  = () => resolve(reader.result);
                                    reader.onerror = reject;
                                    reader.readAsDataURL(blob);
                                }))
                                .catch((err) => {
                                    console.warn(`[TexText2Math] [Fail] フォント取得 ${abs}`, err);
                                    return null;
                                })
                        );
                    }
                    const data = await this.#fontCache.get(abs);
                    if (data) {
                        result = result.split(u).join(data);
                    }
                }
            )
        );
        return result;
    }
}

// new TexText2Math({ texPlace: "texPlace", texSource: "texSource" });
