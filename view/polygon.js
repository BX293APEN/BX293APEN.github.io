/**
 * # Polygon
 *
 * canvas に回転する多角形 (n角形) を描画し続けるクラス。
 * 1回転するごとに `n` が `0.1` ずつ増え、`maxPolygon` (デフォルト `50`) に達すると初期値へ戻る。
 *
 * ## コンストラクタ引数 (`{}` オブジェクトのメンバ)
 *
 * | 名前 | 型 | デフォルト | 説明 |
 * | --- | --- | --- | --- |
 * | `place` | `string` | `"cv"` | 描画先 `<canvas>` の ID |
 * | `n` | `number` | `3` | 多角形の初期値 (n角形のn) |
 * | `min` | `number` | `2.5` | `n` の下限。折り返し後に戻る値。`n` がこれより小さい場合は `n` を下限とする (下記参照) |
 * | `maxPolygon` | `number` | `50` | `n` の最大値。この値に達すると初期値へ戻る。復元時に許可する値の上限 (未満) にもなる |
 * | `time` | `number` | `5` | 1回転にかける時間 (秒) |
 * | `fps` | `number` | `144` | 1秒あたりの更新回数 |
 * | `width` | `number` | `500` | canvas の幅 |
 * | `height` | `number` | `500` | canvas の高さ |
 * | `size` | `number` | `200` | 外接円の半径 |
 * | `bg` | `boolean` | `true` | 背景として表示するか (`position: absolute` + `z-index: -1`) |
 * | `retainStateSessonEnd` | `boolean` | `true` | セッション終了まで `n` を保持するか (下記参照) |
 *
 * ## 下限 (`initPolygon`)
 *
 * | `n` と `min` の関係 | `initPolygon` | 例 |
 * | --- | --- | --- |
 * | `n` が `min` 以下 | `n` | `n = 2`, `min = 2.5` → `2` |
 * | `min` の方が小さい | `min` | `n = 5`, `min = 2.5` → `2.5` |
 *
 * - 開始時の `n` が `min` より大きくても、折り返し後は `min` に戻る
 * - 復元時に許可する値の下限にもなる
 *
 * ## retainStateSessonEnd
 *
 * | 値 | 動作 |
 * | --- | --- |
 * | `false` | 従来どおり。毎回 `n` の初期値から始まる |
 * | `true` | `n` が更新されるたびにセッションストレージへ保存し、再読み込み時はその値から再開する |
 *
 * - `control.js` の `SessionStorageControl` を使うため、`load_js()` で自動的に読み込む
 * - 保存キーは `polygon:{place}:n` (同一ページに複数置いても干渉しない)
 * - `control.js` の読み込みに失敗した場合は、保存せず従来どおり初期値から動作する
 *
 * ## メンバ変数
 *
 * | 名前 | 型 | 説明 |
 * | --- | --- | --- |
 * | `fps` | `number` | 1秒あたりの更新回数 |
 * | `time` | `number` | 1回転にかける時間 (秒) |
 * | `cvs` | `HTMLCanvasElement` | 描画先 canvas |
 * | `parent` | `HTMLElement` | canvas の親要素 |
 * | `ctx` | `CanvasRenderingContext2D` | 2D コンテキスト |
 * | `r` | `number` | 外接円の半径 |
 * | `initPolygon` | `number` | `n` の下限 (`Math.min(n, min)`)。折り返し後に戻る値 |
 * | `maxPolygon` | `number` | `n` の最大値 |
 * | `n` | `number` | 現在の `n` |
 * | `angle` | `number` | 現在の回転角度 (rad) |
 * | `retainStateSessonEnd` | `boolean` | セッション終了まで `n` を保持するか |
 * | `storageKey` | `string` | セッションストレージの保存キー |
 * | `session` | `SessionStorageControl` \| `null` | 保存用オブジェクト。読み込み前・無効時は `null` |
 *
 * ## メソッド
 *
 * | 名前 | 引数 | 戻り値 | 説明 |
 * | --- | --- | --- | --- |
 * | `load_js(src)` | `string` | `Promise<void>` | `control.js` を読み込む |
 * | `start()` | なし | `void` | 描画とアニメーションを開始する |
 * | `restore()` | なし | `void` | セッションストレージから `n` を復元する |
 * | `save()` | なし | `void` | 現在の `n` をセッションストレージへ保存する |
 * | `calc(width, height)` | `number`, `number` | `void` | canvas サイズ・中心・グラデーションを設定する |
 * | `draw()` | なし | `void` | 1フレーム描画する |
 * | `setN(num)` | `number` | `void` | `n` を設定して再描画・保存する |
 * | `animate()` | なし | `void` | 1フレーム分回転させ、次フレームを予約する |
 * | `def_func()` | なし | `void` | 1回転ごとに呼ばれ、`n` を更新・保存する |
 */
class Polygon {
    constructor(
        { 
            place               = "cv", 
            n                   = 3,
            min                 = 2.5,
            time                = 5,
            fps                 = 144,
            width               = 500, 
            height              = 500,
            size                = 200,
            bg                  = true,
            maxPolygon          = 50,
            retainStateSessonEnd = true
        } = {}
    ) {
        this.fps                = fps
        this.time               = time
        this.cvs                = document.getElementById(place);
        this.parent             = this.cvs.parentElement;
        if (bg) {
            this.cvs.style.position         = "absolute";
            this.cvs.style.zIndex           = "-1";
            if (this.parent) {
                this.parent.style.position  = "relative";
            }
        }
        this.ctx                = this.cvs.getContext("2d");
        this.r                  = size;
        this.initPolygon        = Math.min(n, min);
        this.maxPolygon         = maxPolygon;
        this.n                  = n;
        this.calc(width, height);

        this.retainStateSessonEnd = retainStateSessonEnd;
        this.storageKey         = `polygon:${place}:n`;
        this.session            = null;

        if (this.retainStateSessonEnd) {
            // control.js を読み込み、保存済みの n を復元してから開始する
            this.load_js()
                .then(() => {
                    this.session = new SessionStorageControl();
                    this.restore();
                })
                .catch((e) => {
                    console.warn("[polygon] セッションストレージを使用できません:", e);
                })
                .finally(() => this.start());
        } else {
            this.start();
        }
    }

    /**
     * ### load_jsメソッド
     *
     * `control.js` を `<script>` として読み込む。
     * すでに読み込み済み (`SessionStorageControl` が定義済み) なら即座に解決する。
     *
     * | 種別 | 名前 | 型 | デフォルト | 説明 |
     * | --- | --- | --- | --- | --- |
     * | 引数 | `src` | `string` | `"/view/control.js"` | 読み込むJSファイルのパス |
     * | 戻り値 | - | `Promise<void>` | - | 読み込み完了で解決、失敗で拒否される |
     *
     * @param {string} [src="/view/control.js"] 読み込むJSファイルのパス
     * @returns {Promise<void>} 読み込み完了で解決される
     */
    load_js(src = "/view/control.js") {
        return new Promise((resolve, reject) => {
            if (typeof SessionStorageControl !== "undefined") {
                resolve();
                return;
            }
            // 他のPolygonが読み込み中のscriptがあれば、それの完了を待つ
            let script = document.querySelector(`script[data-read-js="${src}"]`);
            if (!script) {
                script = document.createElement("script");
                script.src = src;
                script.async = true;
                script.dataset.readJs = src;
                document.head.appendChild(script);
            }
            script.addEventListener("load", () => resolve());
            script.addEventListener("error", () => reject(new Error(`${src} を読み込めませんでした`)));
        });
    }

    /**
     * ### startメソッド
     *
     * 描画とアニメーションを開始する。
     * (`retainStateSessonEnd` が `true` の場合は、復元が終わってから呼ばれる)
     */
    start() {
        this.draw();
        this.angle  = 0; // 回転角度
        this.animate();
    }

    /**
     * ### restoreメソッド
     *
     * セッションストレージから `n` を読み出し、初期値として設定する。
     *
     * | 条件 | 動作 |
     * | --- | --- |
     * | 保存値がない | 何もしない (コンストラクタ引数の `n` のまま) |
     * | 保存値が数値でない、または `initPolygon` 未満 / `maxPolygon` 以上 | 無視する |
     * | 上記以外 | `this.n` に設定する |
     */
    restore() {
        const saved = this.session.read(this.storageKey);
        if (saved === null) return;
        const value = parseFloat(saved);
        if (Number.isFinite(value) && value >= this.initPolygon && value < this.maxPolygon) {
            this.n = value;
        }
    }

    /**
     * ### saveメソッド
     *
     * 現在の `n` をセッションストレージへ保存する。
     * `session` が無い (`retainStateSessonEnd` が `false`、または読み込み前・失敗) 場合は何もしない。
     */
    save() {
        if (this.session) {
            this.session.write(this.storageKey, this.n);
        }
    }

    calc(width, height){
        this.width              = width
        this.height             = height
        this.cvs.width          = this.width;
        this.cvs.height         = this.height;
        this.centerX            = this.cvs.width / 2;
        this.centerY            = this.cvs.height / 2;

        this.grad               = this.ctx.createLinearGradient(0, 0, this.width, this.height);
        this.grad.addColorStop(0.4,   'rgb(255, 255, 0)');
        this.grad.addColorStop(0.5, 'rgb(0, 255, 255)');
        this.grad.addColorStop(0.6,   'rgb(255, 0, 255)');

    }

    draw() {
        this.ctx.clearRect(0, 0, this.width, this.height);
        this.ctx.beginPath();
        this.ctx.strokeStyle    = this.grad;

        let theta               = this.angle;
        let sides               = Math.floor(this.n * 10000 + 0.5);
        for (let j = 0; j < 4 ; j++) {
            if (sides % 2 == 0) {
                sides           = sides / 2;
            }
            if (sides % 5 == 0) {
                sides           = sides / 5;
            }
        }

        this.ctx.moveTo(
            this.centerX + this.r * Math.cos(theta),
            this.centerY + this.r * Math.sin(theta)
        );

        for (let i = 0; i < sides + 1; i++) {
            theta += Math.PI * 2 / this.n;
            this.ctx.lineTo(
                this.centerX + this.r * Math.cos(theta),
                this.centerY + this.r * Math.sin(theta)
            );
        }

        this.ctx.stroke();
    }

    setN(num) {
        this.n = num;
        this.save();
        this.draw();
    }

    animate() {
        const delta = 2 * Math.PI / (this.fps * this.time);
        this.angle = (this.angle + delta) % (2 * Math.PI);

        // 1回転したかを判定
        if (this.prevAngle > this.angle) { // 角度が0に戻ったら1回転
            this.def_func()
        }
        this.prevAngle = this.angle;

        this.draw();
        requestAnimationFrame(() => this.animate());
    }

    def_func(){
        this.n = this.initPolygon + ((this.n + 0.1 - this.initPolygon) % (this.maxPolygon - this.initPolygon))
        this.save();
        console.clear();
        console.log(`[polygon] ${this.n}角形`)
    }
}
