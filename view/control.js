/**
 * # control.js
 *
 * Cookie / URLクエリ / ローカルストレージ / セッションストレージ を簡単に操作するためのクラス集。
 *
 * ## 収録クラス
 *
 * | クラス名 | 役割 |
 * | --- | --- |
 * | `CookieControl` | Cookieの読み込み・書き込み |
 * | `QueryControl` | URLクエリの読み込み・GET更新・POST更新 |
 * | `LocalStorageControl` | ローカルストレージの読み込み・書き込み |
 * | `SessionStorageControl` | セッションストレージの読み込み・書き込み |
 *
 * ## 注意
 *
 * - 値はすべて **文字列** として扱う
 * - `HttpOnly` 属性はJavaScriptからは付けられないため、本ファイルでは扱わない
 */


/* ========================================================================
 * CookieControl
 * ====================================================================== */

/**
 * ## CookieControl
 *
 * Cookieを操作するクラス。
 */
class CookieControl {
    /**
     * ### コンストラクタ
     *
     * Cookie属性を指定する。省略した属性はデフォルト値が使われる。
     *
     * #### 引数 (`options` オブジェクトのメンバ)
     *
     * | 名前 | 型 | デフォルト | 説明 |
     * | --- | --- | --- | --- |
     * | `path` | `string` | `"/"` | Cookieが有効なパス |
     * | `domain` | `string` | `undefined` | Cookieが有効なドメイン (未指定なら現在のホスト) |
     * | `maxAge` | `number` | `undefined` | 有効期間 (秒)。未指定ならセッションCookie |
     * | `expires` | `Date` | `undefined` | 有効期限。`maxAge` が指定されていればそちらを優先 |
     * | `sameSite` | `"Strict"` \| `"Lax"` \| `"None"` | `"Lax"` | SameSite属性 |
     * | `secure` | `boolean` | 自動判定 | Secure属性 (下記参照) |
     *
     * #### Secure属性のデフォルト
     *
     * | 実行環境 | デフォルト |
     * | --- | --- |
     * | HTTPS / localhost (`window.isSecureContext` が `true`) | `true` (Secure属性を付ける) |
     * | 上記以外 (HTTPなど) | `false` (付けるとブラウザに拒否されるため) |
     *
     * - `sameSite: "None"` の場合は仕様上Secureが必須のため、`secure` は `true` になる
     *
     * @param {Object} [options={}] Cookie属性
     */
    constructor(options = {}) {
        const canSecure =
            typeof window !== "undefined" && window.isSecureContext === true;

        this.options = {
            path: "/",
            domain: undefined,
            maxAge: undefined,
            expires: undefined,
            sameSite: "Lax",
            secure: canSecure,
            ...options,
        };

        if (this.options.sameSite === "None") {
            this.options.secure = true;
        }
    }

    /**
     * ### readメソッド
     *
     * | 種別 | 名前 | 型 | 説明 |
     * | --- | --- | --- | --- |
     * | 引数 | `name` | `string` | 読み込むCookieのタグ名 |
     * | 戻り値 | - | `string` \| `null` | Cookieの値。存在しない場合は `null` |
     *
     * @param {string} name 読み込むCookieのタグ名
     * @returns {string|null} Cookieの値
     */
    read(name) {
        const target = encodeURIComponent(name);
        const pairs = document.cookie ? document.cookie.split("; ") : [];

        for (const pair of pairs) {
            const index = pair.indexOf("=");
            const key = index === -1 ? pair : pair.slice(0, index);
            if (key === target) {
                const raw = index === -1 ? "" : pair.slice(index + 1);
                try {
                    return decodeURIComponent(raw);
                } catch (e) {
                    return raw; // デコードできない場合は生の値を返す
                }
            }
        }
        return null;
    }

    /**
     * ### writeメソッド
     *
     * Cookieを更新する。存在しなければ新規作成する。
     *
     * | 種別 | 名前 | 型 | 説明 |
     * | --- | --- | --- | --- |
     * | 引数 | `name` | `string` | 更新・新規作成するCookieのタグ名 |
     * | 引数 | `value` | `string` | 書き込む値 (文字列以外は文字列に変換される) |
     * | 戻り値 | - | `boolean` | 書き込み後に読み戻せれば `true`、ブラウザに拒否された場合は `false` |
     *
     * @param {string} name 更新・新規作成するCookieのタグ名
     * @param {string} value 書き込む値
     * @returns {boolean} 書き込みに成功したか
     */
    write(name, value) {
        const o = this.options;
        const parts = [
            `${encodeURIComponent(name)}=${encodeURIComponent(String(value))}`,
        ];

        if (o.path) parts.push(`path=${o.path}`);
        if (o.domain) parts.push(`domain=${o.domain}`);
        if (typeof o.maxAge === "number") {
            parts.push(`max-age=${Math.floor(o.maxAge)}`);
        } else if (o.expires instanceof Date) {
            parts.push(`expires=${o.expires.toUTCString()}`);
        }
        if (o.sameSite) parts.push(`SameSite=${o.sameSite}`);
        if (o.secure) parts.push("Secure");

        document.cookie = parts.join("; ");
        return this.read(name) === String(value);
    }
}


/* ========================================================================
 * QueryControl
 * ====================================================================== */

/**
 * ## QueryControl
 *
 * 現在のURLのクエリ (`?a=1&b=2`) を操作するクラス。
 */
class QueryControl {
    /**
     * ### readメソッド
     *
     * 現在のURLに書かれているクエリを読み込む。
     *
     * | 種別 | 名前 | 型 | 説明 |
     * | --- | --- | --- | --- |
     * | 引数 | なし | - | - |
     * | 戻り値 | - | `Object` | `{ "クエリパラメータ名": "クエリの値" }` 形式の辞書 |
     *
     * - 同じパラメータ名が複数ある場合は、後ろの値が採用される
     *
     * @returns {Object<string, string>} クエリの辞書
     */
    read() {
        const result = {};
        const params = new URLSearchParams(window.location.search);
        for (const [key, value] of params) {
            result[key] = value;
        }
        return result;
    }

    /**
     * ### getメソッド
     *
     * GETメソッドのように、クエリを更新したURLへ **ページ遷移** する。
     * 既存のクエリは残したまま、指定したパラメータだけ更新・追加する。
     *
     * | 種別 | 名前 | 型 | 説明 |
     * | --- | --- | --- | --- |
     * | 引数 | `params` | `Object` | `{ 更新・新規作成するパラメータ名: 値 }` 形式の辞書 |
     * | 戻り値 | - | `void` | なし (ページ遷移する) |
     *
     * - 値に `null` または `undefined` を指定すると、そのパラメータは削除される
     *
     * @param {Object<string, *>} params 更新・新規作成するクエリの辞書
     */
    get(params) {
        const url = new URL(window.location.href);
        for (const [key, value] of Object.entries(params)) {
            if (value === null || value === undefined) {
                url.searchParams.delete(key);
            } else {
                url.searchParams.set(key, String(value));
            }
        }
        window.location.assign(url.toString());
    }

    /**
     * ### postメソッド
     *
     * POSTメソッドのように、指定した値を **リクエストボディ** に載せて
     * 現在のURLへ送信する (非表示の `<form method="post">` を作って送信)。
     *
     * | 種別 | 名前 | 型 | 説明 |
     * | --- | --- | --- | --- |
     * | 引数 | `params` | `Object` | `{ 更新・新規作成するパラメータ名: 値 }` 形式の辞書 |
     * | 戻り値 | - | `boolean` | 送信できた場合 `true`、`<body>` が無いなど不可能な場合 `false` |
     *
     * #### getメソッドとの違い
     *
     * | 項目 | `get` | `post` |
     * | --- | --- | --- |
     * | 値の送信先 | URLのクエリ文字列 | リクエストボディ |
     * | URLへの表示 | 表示される | 表示されない |
     * | 既存クエリ | 残す (マージ) | URLにそのまま残る |
     * | サーバー側の要件 | なし (静的ページ可) | POSTを受け付ける必要あり |
     *
     * - 静的ホスティング (GitHub Pagesなど) ではPOSTが拒否される (405エラー) ことがある
     *
     * @param {Object<string, *>} params 更新・新規作成するクエリの辞書
     * @returns {boolean} 送信できたか
     */
    post(params) {
        if (typeof document === "undefined" || !document.body) {
            return false;
        }

        const form = document.createElement("form");
        form.method = "post";
        form.action = window.location.href;
        form.style.display = "none";

        for (const [key, value] of Object.entries(params)) {
            const input = document.createElement("input");
            input.type = "hidden";
            input.name = key;
            input.value = String(value);
            form.appendChild(input);
        }

        document.body.appendChild(form);
        form.submit();
        return true;
    }
}


/* ========================================================================
 * LocalStorageControl
 * ====================================================================== */

/**
 * ## LocalStorageControl
 *
 * ローカルストレージ (`window.localStorage`) を操作するクラス。
 */
class LocalStorageControl {
    /**
     * ### readメソッド
     *
     * | 種別 | 名前 | 型 | 説明 |
     * | --- | --- | --- | --- |
     * | 引数 | `name` | `string` | 読み込むローカルストレージのタグ名 |
     * | 戻り値 | - | `string` \| `null` | 保存されている値。存在しない・利用不可の場合は `null` |
     *
     * @param {string} name 読み込むローカルストレージのタグ名
     * @returns {string|null} 保存されている値
     */
    read(name) {
        try {
            return window.localStorage.getItem(name);
        } catch (e) {
            return null; // プライベートモード等で利用不可の場合
        }
    }

    /**
     * ### writeメソッド
     *
     * ローカルストレージを更新する。存在しなければ新規作成する。
     *
     * | 種別 | 名前 | 型 | 説明 |
     * | --- | --- | --- | --- |
     * | 引数 | `name` | `string` | 更新・新規作成するローカルストレージのタグ名 |
     * | 引数 | `value` | `string` | 書き込む値 (文字列以外は文字列に変換される) |
     * | 戻り値 | - | `boolean` | 成功なら `true`、容量超過・利用不可なら `false` |
     *
     * @param {string} name 更新・新規作成するローカルストレージのタグ名
     * @param {string} value 書き込む値
     * @returns {boolean} 書き込みに成功したか
     */
    write(name, value) {
        try {
            window.localStorage.setItem(name, String(value));
            return true;
        } catch (e) {
            return false;
        }
    }
}

/* ========================================================================
 * SessionStorageControl
 * ====================================================================== */

/**
 * ## SessionStorageControl
 *
 * セッションストレージ (`window.sessionStorage`) を操作するクラス。
 *
 * ### LocalStorageControlとの違い
 *
 * | 項目 | `LocalStorageControl` | `SessionStorageControl` |
 * | --- | --- | --- |
 * | 保存先 | `window.localStorage` | `window.sessionStorage` |
 * | 保持期間 | 明示的に削除するまで残る | タブ (ブラウジングコンテキスト) を閉じると消える |
 * | 共有範囲 | 同一オリジンの全タブで共有 | 同一オリジンでもタブごとに独立 |
 */
class SessionStorageControl {
    /**
     * ### readメソッド
     *
     * | 種別 | 名前 | 型 | 説明 |
     * | --- | --- | --- | --- |
     * | 引数 | `name` | `string` | 読み込むセッションストレージのタグ名 |
     * | 戻り値 | - | `string` \| `null` | 保存されている値。存在しない・利用不可の場合は `null` |
     *
     * @param {string} name 読み込むセッションストレージのタグ名
     * @returns {string|null} 保存されている値
     */
    read(name) {
        try {
            return window.sessionStorage.getItem(name);
        } catch (e) {
            return null; // プライベートモード等で利用不可の場合
        }
    }

    /**
     * ### writeメソッド
     *
     * セッションストレージを更新する。存在しなければ新規作成する。
     *
     * | 種別 | 名前 | 型 | 説明 |
     * | --- | --- | --- | --- |
     * | 引数 | `name` | `string` | 更新・新規作成するセッションストレージのタグ名 |
     * | 引数 | `value` | `string` | 書き込む値 (文字列以外は文字列に変換される) |
     * | 戻り値 | - | `boolean` | 成功なら `true`、容量超過・利用不可なら `false` |
     *
     * @param {string} name 更新・新規作成するセッションストレージのタグ名
     * @param {string} value 書き込む値
     * @returns {boolean} 書き込みに成功したか
     */
    write(name, value) {
        try {
            window.sessionStorage.setItem(name, String(value));
            return true;
        } catch (e) {
            return false;
        }
    }
}

/**
 * # DownloadFile
 *
 * ボタンのクリックでファイルをダウンロードさせるクラス。
 *
 * ## コンストラクタ引数
 *
 * | 引数 | 型 | 既定値 | 説明 |
 * |------|----|--------|------|
 * | `placeID` | `string` | (必須) | クリックを受けるボタンの ID |
 * | `content` | `string \| (() => string)` | (必須) | ファイルの中身。関数ならクリックのたびに呼び出す |
 * | `fileName` | `string` | (必須) | 保存するファイル名 |
 * | `mimeType` | `string` | `"text/plain"` | MIME タイプ |
 *
 * ## メンバ変数
 *
 * | 名前 | 型 | 説明 |
 * |------|----|------|
 * | `btn` | `HTMLElement` | クリックを受けるボタン |
 * | `content` | `string \| (() => string)` | ファイルの中身、またはそれを返す関数 |
 * | `fileName` | `string` | 保存するファイル名 |
 * | `mimeType` | `string` | MIME タイプ |
 *
 * ## メソッド
 *
 * | 名前 | 引数 | 戻り値 | 説明 |
 * |------|------|--------|------|
 * | `download()` | なし | `void` | `File` を作ってダウンロードする |
 * | `static save(file)` | `File \| Blob` と `string`(任意) | `void` | 与えられた `File` / `Blob` をダウンロードさせる(PNG 保存でも使う) |
 */
class DownloadFile{
    constructor (
        placeID,
        content,
        fileName,
        mimeType = "text/plain"
    ){
        this.btn      = document.getElementById(placeID);
        this.content  = content;
        this.fileName = fileName;
        this.mimeType = mimeType;
        this.btn.addEventListener(
            "click", () => {
                this.download();
            }
        );
    }
    download(){
        // 関数なら、クリックした時点の内容を取得する
        const body = typeof this.content === "function"
            ? this.content()
            : this.content;
        const file = new File([body], this.fileName, { type: this.mimeType });
        DownloadFile.save(file);
    }
    static save(file, fileName = file.name){
        const url  = URL.createObjectURL(file);
        const a    = document.createElement("a");
        a.href     = url;
        a.download = fileName;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }
}


/* ========================================================================
 * エクスポート
 * ====================================================================== */

if (typeof window !== "undefined") {
    window.CookieControl = CookieControl;
    window.QueryControl = QueryControl;
    window.LocalStorageControl = LocalStorageControl;
    window.SessionStorageControl = SessionStorageControl;
}
if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        CookieControl,
        QueryControl,
        LocalStorageControl,
        SessionStorageControl,
    };
}


/*
 * ========================================================================
 * 【参考】このcontrol.jsを外部から読み込む場合の関数の書き方
 * ========================================================================
 *
 * ## read_js (オブジェクト内ではメソッド化してthis.read_js()で読みこむこと推奨)
 *
 * | 種別 | 名前 | 型 | デフォルト | 説明 |
 * | --- | --- | --- | --- | --- |
 * | 引数 | `file` | `string` | `"control.js"` | 読み込むJSファイルのパス |
 * | 戻り値 | - | `Promise<void>` | - | 読み込み完了で解決、失敗で拒否される |

 * ```js
 * read_js(file = "/view/control.js") {
 *     return new Promise((resolve, reject) => {
 *         const script = document.createElement("script");
 *         script.src = file;
 *         script.async = true;
 *         script.onload = () => resolve();
 *         script.onerror = () => reject(new Error(`${file} を読み込めませんでした`));
 *         document.head.appendChild(script);
 *     });
 * }

 *  read_js(file = "/view/control.js") {
 *      return new Promise((resolve, reject) => {
 *          if (document.querySelector(`script[data-read-js="${file}"]`) && typeof LocalStorageControl !== "undefined") {
 *              resolve();
 *              return;
 *          }
 *          const script = document.createElement("script");
 *          script.src = file;
 *          script.async = true;
 *          script.dataset.readJs = file;
 *          script.onload = () => resolve();
 *          script.onerror = () => reject(new Error(`${file} を読み込めませんでした`));
 *          document.head.appendChild(script);
 *      });
 *  }
 * ```
 */
