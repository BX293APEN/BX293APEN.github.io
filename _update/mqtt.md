

### 主な制御パケット

| パケット | 方向 | 説明 |
|----------|------|------|
| CONNECT | Client → Broker | 接続要求（ClientId、認証情報、Keep Aliveなどを含む） |
| CONNACK | Broker → Client | 接続要求に対する応答 |
| PUBLISH | 双方向 | メッセージの送信 |
| PUBACK | 双方向 | QoS 1のPUBLISHに対する応答 |
| SUBSCRIBE | Client → Broker | トピックの購読要求 |
| SUBACK | Broker → Client | 購読要求に対する応答 |
| UNSUBSCRIBE | Client → Broker | 購読の解除要求 |
| PINGREQ / PINGRESP | Client ⇄ Broker | Keep Alive用の死活監視 |
| DISCONNECT | Client → Broker | 正常切断の通知 |

### 付随機能

| 機能 | 説明 |
|------|------|
| Retain | ブローカがトピックごとに最新メッセージ1件を保持し、新規購読者へ即座に配信する |
| Last Will | クライアントが異常切断した際、ブローカが代わりに指定メッセージを発行する |
| Clean Session（3.1.1）/ Clean Start（5.0） | 切断後に購読情報や未配信メッセージを保持するかどうかを指定する |
| Keep Alive | 一定時間通信がない場合にPINGで接続の生存を確認する |

### 処理フロー

QoS 1で、パブリッシャが `Hello World` というメッセージをトピック `greeting/hello` に送信し、サブスクライバが受信する流れを示す。

```mermaid
sequenceDiagram
    autonumber
    participant Pub as パブリッシャ
    participant Broker as ブローカ
    participant Sub as サブスクライバ

    Note over Sub,Broker: 購読の準備
    Sub->>Broker: CONNECT
    Broker-->>Sub: CONNACK
    Sub->>Broker: SUBSCRIBE (greeting/hello, QoS1)
    Broker-->>Sub: SUBACK

    Note over Pub,Broker: メッセージの発行
    Pub->>Broker: CONNECT
    Broker-->>Pub: CONNACK
    Pub->>Pub: ペイロード "Hello World" を生成
    Pub->>Broker: PUBLISH (greeting/hello, "Hello World", QoS1)
    Broker->>Broker: トピックと購読情報を照合
    Broker-->>Pub: PUBACK

    Note over Broker,Sub: メッセージの配送
    Broker->>Sub: PUBLISH (greeting/hello, "Hello World", QoS1)
    Sub->>Sub: コールバックでメッセージを処理
    Sub-->>Broker: PUBACK

    Pub->>Broker: DISCONNECT
    Sub->>Broker: DISCONNECT
```

### ステップ詳細

内部処理は、**処理を行っている主体を送信者**とし、受信者欄には `送信なし<br>(内部の処理)` と記載する。

| ステップ | 送信者 | 受信者 | 送信物 | 格納場所 | 受信後の処理 |
|----------|--------|--------|--------|----------|--------------|
| 1 | サブスクライバ | ブローカ | CONNECT（ClientId、Keep Alive、Clean Session） | ブローカのセッション管理領域 | 認証・ClientIdの重複確認を行い、セッションを作成する |
| 2 | ブローカ | サブスクライバ | CONNACK（Return Code、Session Present） | サブスクライバの接続状態（メモリ） | 接続成功を確認し、接続済み状態へ遷移する |
| 3 | サブスクライバ | ブローカ | SUBSCRIBE（トピックフィルタ `greeting/hello`、QoS1、Packet ID） | ブローカのサブスクリプションテーブル | 権限を確認し、購読情報を登録する |
| 4 | ブローカ | サブスクライバ | SUBACK（Packet ID、付与されたQoS） | サブスクライバの購読状態（メモリ） | 購読成功を確認する |
| 5 | パブリッシャ | ブローカ | CONNECT（ClientId、Keep Alive、Clean Session） | ブローカのセッション管理領域 | 認証・ClientIdの重複確認を行い、セッションを作成する |
| 6 | ブローカ | パブリッシャ | CONNACK（Return Code、Session Present） | パブリッシャの接続状態（メモリ） | 接続成功を確認し、接続済み状態へ遷移する |
| 7 | パブリッシャ | 送信なし<br>(内部の処理) | なし | パブリッシャのメモリ（送信バッファ） | 文字列 `Hello World` をバイト列のペイロードとして準備する |
| 8 | パブリッシャ | ブローカ | PUBLISH（トピック `greeting/hello`、ペイロード `Hello World`、QoS1、Packet ID） | パブリッシャの未確認メッセージ領域（PUBACK受信まで保持） | ブローカがメッセージを受理する |
| 9 | ブローカ | 送信なし<br>(内部の処理) | なし | ブローカのメモリ（必要に応じてRetainストア・セッションキュー） | トピックと購読情報を照合し、配送先を決定する |
| 10 | ブローカ | パブリッシャ | PUBACK（Packet ID） | パブリッシャの未確認メッセージ領域 | 対応するPacket IDのメッセージを破棄し、送信完了とする |
| 11 | ブローカ | サブスクライバ | PUBLISH（トピック `greeting/hello`、ペイロード `Hello World`、QoS1、Packet ID） | ブローカの配送待ちキュー（PUBACK受信まで保持） | サブスクライバがメッセージを受信する |
| 12 | サブスクライバ | 送信なし<br>(内部の処理) | なし | サブスクライバのメモリ（受信バッファ） | 受信コールバックを呼び出し、`Hello World` をアプリケーションで処理する |
| 13 | サブスクライバ | ブローカ | PUBACK（Packet ID） | ブローカの配送待ちキュー | 該当メッセージをキューから破棄し、配送完了とする |
| 14 | パブリッシャ / サブスクライバ | ブローカ | DISCONNECT | ブローカのセッション管理領域 | Clean Sessionの場合はセッション情報を破棄し、TCP接続を閉じる |



## MQTT over QUIC




### MQTT over QUICの概要



#### 接続確立の往復回数（理論値）

| 方式 | CONNECTを送れるまで | CONNACK受信まで（合計） | 備考 |
|------|----------------------|--------------------------|------|
| MQTT over TCP | 1 RTT（TCP） | 2 RTT | 平文の場合 |
| MQTT over TLS/TCP（TLS 1.3） | 2 RTT（TCP + TLS） | 3 RTT | TCPとTLSのハンドシェイクが直列 |
| MQTT over QUIC（初回） | 1 RTT（QUIC + TLS統合） | 2 RTT | 暗号化込み |
| MQTT over QUIC（0-RTT再接続） | 0 RTT | 1 RTT | 初回パケットにCONNECTを載せられる |

> 上記は理論上の往復回数であり、実際の遅延は回線やサーバ実装、設定に依存する。

#### Hello Worldの送受信シーケンス

QUICハンドシェイクは1つの箱に抽象化し（詳細は別項目で扱う）、その後の `Hello World` がサブスクライバに届くまでの流れを示す。ここではシングルストリームモードを想定し、MQTTパケットはすべてQUICの1本の双方向ストリーム上で送受信されるものとする。

##### QoS 0

```mermaid
sequenceDiagram
    autonumber
    participant Pub as パブリッシャ
    participant Broker as ブローカ
    participant Sub as サブスクライバ

    rect rgb(235, 235, 235)
    Note over Sub,Broker: QUICハンドシェイク
    end
    Sub->>Broker: MQTT CONNECT
    Broker-->>Sub: MQTT CONNACK
    Sub->>Broker: SUBSCRIBE (greeting/hello, QoS0)
    Broker-->>Sub: SUBACK

    rect rgb(235, 235, 235)
    Note over Pub,Broker: QUICハンドシェイク
    end
    Pub->>Broker: MQTT CONNECT
    Broker-->>Pub: MQTT CONNACK

    Pub->>Pub: ペイロード "Hello World" を生成
    Pub->>Broker: PUBLISH (greeting/hello, "Hello World", QoS0)
    Broker->>Broker: トピックと購読情報を照合
    Broker->>Sub: PUBLISH (greeting/hello, "Hello World", QoS0)
    Sub->>Sub: コールバックでメッセージを処理
```

##### QoS 1

```mermaid
sequenceDiagram
    autonumber
    participant Pub as パブリッシャ
    participant Broker as ブローカ
    participant Sub as サブスクライバ

    rect rgb(235, 235, 235)
    Note over Sub,Broker: QUICハンドシェイク
    end
    Sub->>Broker: MQTT CONNECT
    Broker-->>Sub: MQTT CONNACK
    Sub->>Broker: SUBSCRIBE (greeting/hello, QoS1)
    Broker-->>Sub: SUBACK

    rect rgb(235, 235, 235)
    Note over Pub,Broker: QUICハンドシェイク
    end
    Pub->>Broker: MQTT CONNECT
    Broker-->>Pub: MQTT CONNACK

    Pub->>Pub: ペイロード "Hello World" を生成
    Pub->>Broker: PUBLISH (greeting/hello, "Hello World", QoS1)
    Broker->>Broker: トピックと購読情報を照合
    Broker-->>Pub: PUBACK
    Broker->>Sub: PUBLISH (greeting/hello, "Hello World", QoS1)
    Sub->>Sub: コールバックでメッセージを処理
    Sub-->>Broker: PUBACK
```

| 比較項目 | QoS 0 | QoS 1 |
|----------|-------|-------|
| パブリッシャ → ブローカのPUBACK | なし | あり |
| ブローカ → サブスクライバのPUBACK | なし | あり |
| 再送 | なし | PUBACKが返らなければ再送（重複の可能性あり） |
| パケット数（PUBLISH関連） | 2 | 4 |


### 動作モード（EMQXの場合）

EMQXではクライアントとの間に2つの動作モードがある。

| 項目 | シングルストリームモード | マルチストリームモード |
|------|--------------------------|------------------------|
| 概要 | 1本の双方向QUICストリームにMQTTパケットをすべて載せる | 複数のQUICストリームでMQTTパケットを運ぶ |
| ストリーム構成 | データ用ストリーム1本のみ | 制御ストリーム1本 + 複数のデータストリーム |
| 制御パケット（CONNECT / CONNACK / PINGなど） | 同一ストリーム | 制御ストリームで処理 |
| Pub/Subデータ | 同一ストリーム | データストリームで処理（制御ストリームでも可） |
| 順序保証 | 接続全体で保証 | **ストリームごと**に保証 |
| Head-of-Line Blocking | トピック間で発生しうる | トピック（ストリーム）間では発生しない |
| 優先度・フロー制御 | 接続単位 | ストリーム単位で設定可能 |
| 主なメリット | 高速ハンドシェイク、0-RTT、アドレス移行、損失検知と回復 | 上記に加え、並列処理、優先度付け、部分的な障害隔離、購読遅延の低減 |
| 実装の難易度 | 低い（TCP版に近い） | 高い（ストリーム設計が必要） |

#### マルチストリームでのストリームの割り当て例

クライアント側でストリームの割り当てを自由に決められる。

| 割り当て方針 | 例 |
|--------------|----|
| トピックごと | トピックAとトピックBを別ストリームにし、互いの遅延・ロスの影響を排除する |
| QoSごと | QoS 1用とQoS 0用でストリームを分ける |
| 方向ごと | 送信（Publish）用と購読（Subscribe）用でストリームを分ける |

ブローカ側（EMQX）は、ストリームとパケットを次のように紐づけて処理する。

| 受信したパケット | 応答の送信先ストリーム |
|------------------|------------------------|
| QoS 1のPUBLISH | 受信したストリームと同じストリームでPUBACKを返す（QoS 2も同様） |
| SUBSCRIBE（購読を受け付けたストリーム） | そのストリームでPUBLISHを配送し、QoS 1のPUBACKも同じストリームで受け取る |

> 順序が重要で相関のある複数のトピックは、**同一のストリームに割り当てる**必要がある（順序はストリーム単位でのみ保証されるため）。

### MQTT over QUICの利点

| 利点 | 内容 |
|------|------|
| 接続確立の高速化 | トランスポートとTLSのハンドシェイクが統合されており、MQTTの接続を早く確立できる |
| Head-of-Line Blockingの回避 | ストリームが独立しているため、1つのストリームでのロスが他に波及しない |
| 不安定回線での耐性 | パケットロスやネットワークの揺らぎに強く、再接続が速い |
| 組み込みのセキュリティ | TLS 1.3相当の暗号化・認証が常に有効 |
| コネクションマイグレーション | IPアドレスやポートが変わっても接続を維持できる（NATリバインディングや移動体向け） |
| 輻輳制御の柔軟性 | ユーザ空間実装のため、輻輳制御アルゴリズムの調整・差し替えがしやすい |

### 注意点・課題

| 項目 | 内容 |
|------|------|
| 標準化 | MQTT over QUICはMQTTの標準仕様には含まれていない。EMQXのドキュメントでは、本番導入が可能な水準にあるとしつつ、EMQがOASISでの標準化を推進中と説明されている |
| UDPの利用 | UDPが制限・遮断されるネットワークでは使えない（その場合はTCPへフォールバックする設計が重要） |
| 既定ポート | EMQXのQUICリスナーはUDPの14567番を使用する（TCPの1883/8883とは別） |
| クライアントSDK | 対応SDKは少なく、通常のMQTTクライアントと比べて機能が揃っていない場合がある |
| ロードバランサ | UDPやConnection IDを考慮する必要がある。EMQXのKubernetes構成例ではLoadBalancerよりNodePortでの公開が選ばれている |
| 実装負荷 | ユーザ空間でのQUIC処理のため、CPU使用率やメモリ使用量の評価が必要 |
| 実装の成熟度 | 初期は実験的機能として提供されていた。採用時は使用するバージョンと対応状況の確認が必要 |

### EMQXでの利用

EMQX 5.0でQUICリスナーが導入された。既定では無効のため、設定で有効化する。

#### Dockerでの起動例

```bash
# ## EMQXのQUICリスナーを有効化して起動
# ポート `14567` でQUIC（UDP）を待ち受ける。
docker run -d --name emqx \
  -e EMQX_LISTENERS__QUIC__DEFAULT__ENABLED=true \
  -p 14567:14567/udp \
  emqx/emqx:5.8.8
```

#### 設定ファイル（HOCON）での有効化例

```hocon
# ## listeners.quic.default
# QUICリスナーの設定。QUICはTLS 1.3を内包するため、証明書と秘密鍵が必要になる。
#
# | 項目 | 説明 |
# |------|------|
# | `enabled` | リスナーを有効にするか |
# | `bind` | 待ち受けアドレスとポート（UDP） |
# | `max_connections` | 最大接続数 |
# | `keyfile` | 秘密鍵のパス |
# | `certfile` | サーバ証明書のパス |
listeners.quic.default {
  enabled = true
  bind = "0.0.0.0:14567"
  max_connections = 1024000
  keyfile = "etc/certs/key.pem"
  certfile = "etc/certs/cert.pem"
}
```

有効化後は、`emqx ctl listeners` でQUICリスナーが `running : true` になっていることを確認できる。

### クライアント・周辺ツール

| 名称 | 種別 | 説明 |
|------|------|------|
| NanoSDK | クライアントSDK | MsQuicベースのC言語向けMQTT over QUIC SDK。EMQX 5.0と互換。Java・Pythonのバインディングもある |
| NanoMQ | ブローカ / ブリッジ | 軽量ブローカ。TCP接続のデバイスのデータをQUICでEMQXへブリッジできる（`mqtt-quic://` スキーム） |
| nanomq_cli | CLIツール | `quic conn` / `quic sub` などでQUIC接続や購読を試験できる |
| emqtt-bench | ベンチマーク | MQTTの性能試験ツール。QUICに対応しており、TCP/TLSとの比較計測に使える |
| EMQX Edge | エッジブローカ | エッジ〜クラウド間のブリッジにQUICを使用できる（配下のデバイスはTCPのままでよい） |

#### ブリッジ構成（既存デバイスを変更せずQUICを利用する）

SDKを更新できない既存デバイスがある場合は、デバイスとエッジ間はTCPのまま、エッジとクラウド間のみQUICにする構成が取れる。

```mermaid
flowchart LR
    D1[センサー<br>MQTT over TCP] -->|TCP| E[エッジブローカ<br>NanoMQ / EMQX Edge]
    D2[既存デバイス<br>MQTT over TCP] -->|TCP| E
    E -->|"QUIC (mqtt-quic://)"| C[クラウドのEMQX]
```

#### NanoMQのブリッジ設定例

```conf
# ## ブリッジ接続先
# | 項目 | 説明 |
# |------|------|
# | `bridge.mqtt.emqx.address` | 接続先の `scheme://host:port`。QUICの場合は `mqtt-quic://` |
bridge.mqtt.emqx.address=mqtt-quic://127.0.0.1:14567
```

### 研究の観点（検討事項）

| 観点 | 内容 |
|------|------|
| 性能比較 | TCP / TLS-TCP / QUICでの接続確立時間、スループット、遅延を比較する（パケットロス率や遅延を変えた回線条件で評価） |
| モビリティ | コネクションマイグレーションが、IPアドレス変更時の切断回数・復旧時間に与える効果を評価する |
| マルチストリーム | トピックごとのストリーム割り当てが、Head-of-Line Blockingの回避や優先度制御に与える効果を評価する |
| 0-RTT | 再接続の高速化の効果と、0-RTTデータのリプレイ攻撃への対処（冪等性の確保）を検討する |
| リソース消費 | 組み込み機器でのCPU・メモリ・消費電力、ユーザ空間でのQUIC実装の負荷を評価する |
| 運用面 | UDPが制限される環境でのフォールバック、ロードバランサ・ファイアウォールとの相性を整理する |
| 標準化 | OASISでの標準化動向と、MQTT 5.0との整合性を調査する |

## 代表的なブローカ実装

| 名称 | 種別 | 特徴 |
|------|------|------|
| Eclipse Mosquitto | OSS | 軽量。小規模〜中規模向け |
| EMQX | OSS / 商用 | 大規模クラスタ対応。MQTT 5.0対応。5.0以降でMQTT over QUICのリスナーを提供 |
| NanoMQ | OSS | 軽量なエッジ向けブローカ。NanoSDKによるMQTT over QUICのクライアント実装やQUICブリッジを提供 |
| HiveMQ | 商用 / Community | エンタープライズ向け機能が豊富 |
| AWS IoT Core | マネージド | AWSサービスとの連携が容易 |
| Azure IoT Hub | マネージド | Azureサービスとの連携が容易 |

## まとめ

- MQTTはブローカを介した軽量なPub/Sub型プロトコルで、パブリッシャとサブスクライバが疎結合になる。
- トピックの階層構造とワイルドカードにより、柔軟な購読が行える。
- QoS・Retain・Last Willにより、回線品質や用途に応じた信頼性の制御ができる。
- 低帯域・不安定回線・多数デバイスの環境（IoT）に特に適している。
- MQTT over QUICは、トランスポートをTCPからQUICに置き換え、接続の高速化・Head-of-Line Blockingの回避・コネクションマイグレーションを実現する。EMQX 5.0以降で利用でき、標準化はOASISで進められている。

## 参考資料

| 資料 | URL |
|------|-----|
| EMQX Docs: MQTT over QUIC | https://docs.emqx.com/en/emqx/latest/mqtt-over-quic/introduction.html |
| EMQX Docs: Features and Benefits | https://docs.emqx.com/en/emqx/latest/mqtt-over-quic/features-mqtt-over-quic.html |
| EMQX Docs: Use MQTT over QUIC | https://docs.emqx.com/en/emqx/latest/mqtt-over-quic/getting-started.html |
| EMQX Edge: MQTT over QUIC Bridge | https://docs.emqx.com/en/emqx-edge/latest/bridges/quic-bridge.html |
| MQTT 5.0 仕様（OASIS） | https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html |
