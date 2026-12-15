# PowerShellの使い方

## 汎用コマンド

### 演算子

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `\|` | 前のコマンドの出力を、次のコマンドの入力に渡す(パイプ) | 渡されるのは文字列ではなく**オブジェクト**(プロパティ・メソッドを持ったまま渡る)<br>このページの、組み合わせたコマンドの行で使っている | - | - | - |
| `&&` | 前のコマンドが成功したときだけ、次のコマンドを実行する(AND) | PowerShell 7 以降のみ(Windows PowerShell 5.1 では構文エラー)<br>成功 = `$?` が `True` | - | - | - |
| `\|\|` | 前のコマンドが失敗したときだけ、次のコマンドを実行する(OR) | PowerShell 7 以降のみ(Windows PowerShell 5.1 では構文エラー)<br>失敗 = `$?` が `False` | - | - | - |
| `;` | コマンドを、成否に関係なく順番に実行する(区切り) | 1行に複数のコマンドを書くときに使う<br>`&&` と違い、前のコマンドが失敗しても次を実行する | `Get-Date; Get-Location` | - | - |
| `&` | 呼び出し演算子: 文字列・変数・パスを、コマンドとして実行する | 空白を含むパスのプログラムは、引用符で囲んだだけでは実行されず、文字列として表示されるだけ(`&` が必要)<br>PowerShell 7 以降は、コマンドの末尾に付けるとバックグラウンドジョブになる | - | - | - |
| `>` | コマンドの出力を、ファイルに書き込む(リダイレクト)<br><br>ファイルがあれば上書きする | 既存のファイルの中身は消える(消したくないときは `>>`)<br>文字コードは、Windows PowerShell 5.1 が UTF-16 LE、PowerShell 7 が UTF-8(BOM なし) | - | - | - |
| `>>` | コマンドの出力を、ファイルの末尾に追記する<br><br>リダイレクト<br>ファイルがなければ作る | 既存の中身は消えない(消して書き直すときは `>`) | - | - | - |
| `2>` | コマンドのエラー出力だけを、ファイルに書き込む(リダイレクト) | 通常の出力は画面に出たまま<br>`2>>` なら追記 | `Get-Item C:\nothing 2> err.txt` | - | - |
| `2>&1` | エラー出力を、通常の出力と同じ行き先にまとめる | 書く順番は `> ファイル 2>&1`(両方がファイルへ)<br>PowerShell 5.1 では、外部プログラムのエラー出力をまとめると、エラー扱いの表示(`NativeCommandError`)になることがある | - | - | - |
| `*>` | すべての出力(通常・エラー・警告・詳細・デバッグ・情報)を、ファイルに書き込む | 追記は `*>>`<br>まとめて画面に出すときは `*>&1` | `Get-Item C:\nothing *> all.txt` | - | - |

### 比較・論理演算子

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `-eq` | 左と右が等しいとき真になる(equal) | 文字列は、大文字・小文字を区別しない(区別するときは `-ceq`)<br>`=` ではなく `-eq` を使う(`=` は代入) | `5 -eq 5` | - | - |
| `-ne` | 左と右が等しくないとき真になる(not equal) | 文字列は、大文字・小文字を区別しない(区別するときは `-cne`) | `'a' -ne 'b'` | - | - |
| `-gt` | 左が右より大きいとき真になる(greater than) | `>` ではなく `-gt` を使う(`>` はリダイレクト) | `10 -gt 5` | - | - |
| `-ge` | 左が右以上のとき真になる(greater than or equal) | - | `5 -ge 5` | - | - |
| `-lt` | 左が右より小さいとき真になる(less than) | `<` ではなく `-lt` を使う | `3 -lt 5` | - | - |
| `-le` | 左が右以下のとき真になる(less than or equal) | - | `5 -le 5` | - | - |
| `-like` | 文字列が、ワイルドカードの条件に合うとき真になる | ワイルドカードがないと、完全一致(`-eq` と同じ)になる<br>大文字・小文字を区別しない(区別するときは `-clike`) | - | - | - |
| `-notlike` | 文字列が、ワイルドカードの条件に合わないとき真になる | `-like` の逆 | `'abc' -notlike 'x*'` | - | - |
| `-match` | 文字列が、正規表現に一致するとき真になる | 部分一致(全体に一致させるときは `^` と `$` を付ける)<br>大文字・小文字を区別しない(区別するときは `-cmatch`) | - | - | - |
| `-notmatch` | 文字列が、正規表現に一致しないとき真になる | `-match` の逆 | `'abc' -notmatch '^x'` | - | - |
| `-contains` | 左の配列に、右の値が含まれるとき真になる | 左が配列、右が1つの値(順番を逆にしたものが `-in`) | `1, 2, 3 -contains 2` | - | - |
| `-in` | 左の値が、右の配列に含まれるとき真になる | `-contains` の逆の書き方 | `2 -in 1, 2, 3` | - | - |
| `-and` | 左も右も真のとき真になる(AND) | 条件を `( )` で囲むと、読みやすい | `$_.Status -eq 'OK' -and $_.Class -eq 'USB'` | - | - |
| `-or` | 左と右のどちらかが真のとき真になる(OR) | - | `$_.Class -eq 'USB' -or $_.Class -eq 'Net'` | - | - |
| `-not` | 真と偽を反転する(NOT) | `!` と同じ(`!($x -eq 1)`) | `-not ($a -eq 1)` | - | - |

### 変数・文字列

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `$_` | パイプで流れてきた、いま処理中のオブジェクト | `Where-Object { … }` や `ForEach-Object { … }` の `{ }` の中だけで使える<br>`$PSItem` と同じ | - | - | - |
| `{ }` | スクリプトブロック: 処理をひとまとめにしたもの | `Where-Object` や `ForEach-Object` に、条件・処理として渡す<br>中では `$_` で、流れてきたオブジェクトを使う | `Get-Process \| ForEach-Object { $_.Name }` | - | - |
| `$` | 変数の値を取り出す(`$変数名`) | 代入は `$変数名 = 値`<br>変数名は、大文字・小文字を区別しない<br>`$null`・`$true`・`$false`・`$?` などは、あらかじめ決まっている変数 | `$name = 'iperf3'`<br>`$name` | - | - |
| `$()` | サブ式: 中のコマンドの結果に置き換わる | `"…"` の中でプロパティや式を使うときに必要(`"$($x.Name)"`)<br>`'…'` の中では展開されない | `"今: $(Get-Date)"` | - | - |
| `'文字列'` | シングルクォート: 中身を、そのままの文字列として扱う(展開しない) | `$変数` も、そのまま文字として扱う<br>`'` を書くときは `''` と2つ重ねる | `'$name'` | - | - |
| `"文字列"` | ダブルクォート: `$変数`・`$()` は展開し、空白は文字として扱う | 特別な文字を打ち消すのは、`\` ではなくバッククォート(キーボードの `Shift` + `@`)<br>`"$name TCP"` のように、変数のあとに続けて書ける | `"$name TCP"` | - | - |

### ファイル・フォルダ

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `ls` | ファイル・フォルダの一覧を表示する(`Get-ChildItem` の別名) | bash の `-l` `-a` などは使えない(隠しファイルは `-Force`) | - | - | ls |

### PowerShell

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-CimInstance` | CIM(Windows の管理情報)からハードウェア・OSの情報を取得する | PowerShell で実行 | - | - | Get-CimInstance |
| `Select-Object` | オブジェクトの、必要なプロパティ・行だけを取り出す | PowerShell で実行 | - | - | Select-Object |
| `Where-Object` | パイプで渡されたオブジェクトのうち、条件に合うものだけを取り出す | PowerShell で実行<br>条件は、`$_` と比較演算子で書く | - | - | Where-Object |

## CPU

### 周波数

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-CimInstance Win32_Processor \| Select-Object -ExpandProperty CurrentClockSpeed` | 現在のCPU周波数 [MHz] | PowerShell で実行 | - | - | Get-CimInstance, Select-Object |

## デバイス

### USB

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-PnpDevice` | PnP(プラグアンドプレイ)デバイスの一覧を取得する | PowerShell で実行<br>`-PresentOnly` を付けないと、過去に接続して今は外したデバイスも出る | - | - | Get-PnpDevice |
| `Get-PnpDevice -PresentOnly \| Where-Object { $_.InstanceId -match '^USB' }` | 現在接続中のデバイスのうち、InstanceId が `USB` で始まるもの(USB デバイス)だけを一覧表示する | PowerShell で実行<br>Linux の `lsusb` に近い<br>`^USB` は `USBSTOR\…`(USB ストレージ)にも一致する | - | - | Get-PnpDevice, Where-Object |

## ネットワーク

### 疎通確認

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Test-NetConnection` | 相手への疎通(ping・ポートへの接続・経路)を確認する | PowerShell で実行<br>`tnc` は別名 | - | - | Test-NetConnection |
| `Test-NetConnection -ComputerName [IPアドレス/ドメイン名] -port [ポート番号]` | 指定した相手の、指定したポートに TCP で接続できるか調べる | PowerShell で実行<br>`TcpTestSucceeded` が `True` なら接続できた<br>相手のファイアウォールで ping(ICMP)を止めていると、`PingSucceeded` が `False` でも接続できることがある | - | - | Test-NetConnection |

### ファイアウォール

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-NetFirewallRule` | ファイアウォール規則の一覧を取得する | PowerShell で実行<br>そのまま実行すると、規則の数が多く、すべての項目が出る | - | - | Get-NetFirewallRule |
| `New-NetFirewallRule` | ファイアウォール規則を新しく作る | 管理者として実行した PowerShell が必要<br>消すときは `Remove-NetFirewallRule` | - | - | New-NetFirewallRule |
| `New-NetFirewallRule -DisplayName 'iperf3 TCP' -Direction Inbound -Protocol TCP -LocalPort 5201 -Action Allow -Profile Any` | iperf3 サーバ(TCP 5201)への受信を許可する規則を作る | 管理者として実行した PowerShell が必要<br>iperf3 の `-u`(UDP)で測るときは、`-Protocol UDP` で別の規則が必要<br>接続できるかは、相手側から `Test-NetConnection` で確認できる | - | - | New-NetFirewallRule |
| `Enable-NetFirewallRule` | 無効になっているファイアウォール規則を、有効にする | 管理者として実行した PowerShell が必要<br>無効にするときは `Disable-NetFirewallRule` | - | - | Enable-NetFirewallRule |
| `Get-NetFirewallRule \| Where-Object { $_.DisplayName -like 'エコー要求' } \| Enable-NetFirewallRule` | 表示名が `エコー要求` の規則を有効にする(ping を受け付けるようにする) | 管理者として実行した PowerShell が必要<br>`-like` はワイルドカードがないと完全一致になる。実際の規則名は `ファイルとプリンターの共有 (エコー要求 - ICMPv4 受信)` のように長いので、`'*エコー要求*'` と書くことが多い<br>規則を新しく作るのではなく、もともとある規則を有効にする | - | - | Enable-NetFirewallRule, Get-NetFirewallRule, Where-Object |