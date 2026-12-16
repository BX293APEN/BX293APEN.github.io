# PowerShellの使い方

## 汎用コマンド

### 実行環境・ヘルプ

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` | 自分のユーザーだけ、自分で書いたスクリプト(`.ps1`)は実行でき、ダウンロードしたスクリプトは署名がないと実行できない設定にする(<b>`.ps1` ファイルを実行するのに必要</b>) | Windows の PowerShell のみ(Linux・macOS の PowerShell 7 では使えない)<br>`-Scope CurrentUser` なので、管理者として実行しなくてよい<br>確認が出たら `Y` を入力する<br>コマンドを手で入力して実行するときは、この設定の影響を受けない(`.ps1` ファイルを実行するときだけ) | - | - | Set-ExecutionPolicy |
| `Get-ExecutionPolicy -List` | 実行ポリシーの設定を、範囲(スコープ)ごとに一覧表示する | 上にあるスコープほど優先される(`Undefined` は未設定)<br>いま実際に効いている設定は、`-List` なしの `Get-ExecutionPolicy` で確認できる | - | - | Get-ExecutionPolicy |
| `.\[ファイル名].ps1` | ps1 ファイル(スクリプト)を実行する | 今いるフォルダのファイルでも、`.\` を付ける必要がある(bash の `./`)<br>「このシステムではスクリプトの実行が無効」と出たら、`Set-ExecutionPolicy` が必要<br>空白を含むパスは `& '.\my script.ps1'` のように、`&` と引用符を使う | - | - | - |
| `powershell -ExecutionPolicy Bypass -File .\[ファイル名].ps1` | 実行ポリシーを、今回だけ無視して、ps1 ファイルを実行する | 実行ポリシーの設定そのものは変わらない<br>PowerShell 7 は `powershell` ではなく `pwsh` で起動する | - | - | - |
| `Unblock-File` | インターネットからダウンロードしたファイルの「ブロック」(取得元の印)を外す | `RemoteSigned` のとき、ダウンロードした ps1 は、このままでは実行できない<br>中身を確認してから外す(外すと、確認なしで実行できるようになる) | - | - | Unblock-File |
| `$PSVersionTable` | PowerShell のバージョンなどの情報を表示する | `PSVersion` が `5.1` なら Windows PowerShell(`powershell.exe`)、`7` 以降なら PowerShell 7(`pwsh.exe`)<br>`&&` `\|\|` は 7 以降のみ | - | - | - |
| `Get-Help` | コマンドの説明・オプション・使用例を表示する | bash の `man` に近い<br>ヘルプが入っていないときは `Update-Help`(管理者として実行)<br>`Get-Help [コマンド名] -Online` でブラウザに表示する | - | - | Get-Help |
| `Update-Help` | ヘルプのファイルをダウンロードして、更新する | 管理者として実行した PowerShell が必要<br>インターネットに接続できる必要がある | - | - | Update-Help |
| `Get-Command` | 使えるコマンド(コマンドレット・別名・関数・プログラム)を探す | ワイルドカードが使える(`Get-Command *firewall*`)<br>bash の `which` のように、コマンドの場所も調べられる(`Get-Command git`) | - | - | Get-Command |
| `Get-Member` | パイプで渡されたオブジェクトの、プロパティ・メソッドの一覧を表示する | `Where-Object` や `Select-Object` に何と書けるか調べるときに使う<br>例: `Get-Process \| Get-Member` | - | - | Get-Member |
| `Get-Alias` | 別名(エイリアス)の一覧・元のコマンドを調べる | `Get-Alias ls` なら、`ls` が `Get-ChildItem` の別名だとわかる<br>`Get-Alias -Definition Get-ChildItem` で、逆引きもできる | - | - | Get-Alias |
| `Clear-Host` | 画面の表示を消す | 別名は `cls` と `clear` | - | - | Clear-Host |
| `Get-History` | 今のウィンドウで入力したコマンドの履歴を表示する | `↑` キーでも、前のコマンドを呼び出せる<br>ウィンドウを閉じても残る履歴のファイルは、`(Get-PSReadLineOption).HistorySavePath` | - | - | Get-History |
| `Start-Transcript` | 画面のやり取り(入力と出力)を、ファイルに記録し始める | 止めるときは `Stop-Transcript`<br>ファイル名を省略すると、ドキュメントフォルダなどに自動で作られる | - | - | Start-Transcript |
| `$PROFILE` | PowerShell の起動時に、自動で実行されるスクリプトのパス | ファイルがないときは、自分で作る(`New-Item -Path $PROFILE -ItemType File -Force`)<br>実行ポリシーの影響を受ける<br>PowerShell 7 と 5.1 では、別のファイルになる | - | - | New-Item |

### 共通パラメータ

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `-WhatIf` | 実際には実行せずに、何が起きるかだけを表示する | `Remove-Item` `Stop-Process` `Move-Item` など、変更を加えるコマンドで使える<br>実行する前の確認に使う(確認できたら `-WhatIf` を外して実行する) | `Remove-Item .\old -Recurse -WhatIf` | - | - |
| `-Confirm` | 実行する前に、1つずつ確認を求める | 変更を加えるコマンドで使える<br>確認で `Y`(はい)・`N`(いいえ)・`A`(すべてはい)などを選ぶ | `Remove-Item .\*.tmp -Confirm` | - | - |
| `-ErrorAction` | エラーが起きたときの動作を指定する | `SilentlyContinue`: エラーを表示せずに続ける(bash の `2>/dev/null` に近い)<br>`Stop`: そこで止める(`try` / `catch` で捕まえるのに必要)<br>`Continue`: エラーを表示して続ける(既定) | `Get-Item C:\nothing -ErrorAction SilentlyContinue` | - | - |

### 演算子

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `\|` | 前のコマンドの出力を、次のコマンドの入力に渡す(パイプ) | 渡されるのは文字列ではなく<b>オブジェクト</b>(プロパティ・メソッドを持ったまま渡る)<br>このページの、組み合わせたコマンドの行で使っている | - | - | - |
| `&&` | 前のコマンドが成功したときだけ、次のコマンドを実行する(AND) | PowerShell 7 以降のみ(Windows PowerShell 5.1 では構文エラー)<br>成功 = `$?` が `True` | - | - | - |
| `\|\|` | 前のコマンドが失敗したときだけ、次のコマンドを実行する(OR) | PowerShell 7 以降のみ(Windows PowerShell 5.1 では構文エラー)<br>失敗 = `$?` が `False` | - | - | - |
| `;` | コマンドを、成否に関係なく順番に実行する(区切り) | 1行に複数のコマンドを書くときに使う<br>`&&` と違い、前のコマンドが失敗しても次を実行する | `Get-Date; Get-Location` | - | - |
| `` ` `` | バッククォート: 行末に書いて、コマンドを次の行に続ける(行の継続) | `` ` `` の直後には、何も書かない(空白があると、続きにならずエラーになる)<br>キーボードは `Shift` + `@`(日本語配列)<br>bash の `\` に当たる(PowerShell では `\` ではない)<br>`\|` `,` `(` `{` の行末は、`` ` `` がなくても次の行に続く | `` Get-ChildItem C:\Windows ` ``<br>`    -Filter *.exe` | - | - |
| `&` | 呼び出し演算子: 文字列・変数・パスを、コマンドとして実行する | 空白を含むパスのプログラムは、引用符で囲んだだけでは実行されず、文字列として表示されるだけ(`&` が必要)<br>PowerShell 7 以降は、コマンドの末尾に付けるとバックグラウンドジョブになる | - | - | - |
| `>` | コマンドの出力を、ファイルに書き込む(リダイレクト)<br><br>ファイルがあれば上書きする | 既存のファイルの中身は消える(消したくないときは `>>`)<br>文字コードは、Windows PowerShell 5.1 が UTF-16 LE、PowerShell 7 が UTF-8(BOM なし) | - | - | - |
| `>>` | コマンドの出力を、ファイルの末尾に追記する<br><br>リダイレクト<br>ファイルがなければ作る | 既存の中身は消えない(消して書き直すときは `>`) | - | - | - |
| `2>` | コマンドのエラー出力だけを、ファイルに書き込む(リダイレクト) | 通常の出力は画面に出たまま<br>`2>>` なら追記 | `Get-Item C:\nothing 2> err.txt` | - | - |
| `2>&1` | エラー出力を、通常の出力と同じ行き先にまとめる | 書く順番は `> ファイル 2>&1`(両方がファイルへ)<br>PowerShell 5.1 では、外部プログラムのエラー出力をまとめると、エラー扱いの表示(`NativeCommandError`)になることがある | - | - | - |
| `*>` | すべての出力(通常・エラー・警告・詳細・デバッグ・情報)を、ファイルに書き込む | 追記は `*>>`<br>まとめて画面に出すときは `*>&1` | `Get-Item C:\nothing *> all.txt` | - | - |
| `<` | (使えない)ファイルの中身を、コマンドの入力に渡す bash の `<` に当たるものはない | `<` は PowerShell では予約されていて、使うと構文エラーになる<br>代わりに `Get-Content [ファイル] \| [コマンド]` と書く | - | - | Get-Content |
| `..` | 範囲演算子: 整数の連続した並びを作る | `1..5` は `1` `2` `3` `4` `5`<br>`5..1` なら、逆順になる<br>bash の `{1..5}` に当たる | `1..5 \| ForEach-Object { $_ * 2 }` | - | ForEach-Object |
| `#` | コメント: この記号から行末までは、実行されない | 複数行のコメントは `<#` と `#>` で囲む | `Get-Date # 今の日時` | - | - |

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
| `@' … '@` | ヒアストリング: 複数行の文字列を、そのまま書く(bash の `<<'EOF'`) | `@'` と `'@` は、それぞれ<b>行の先頭</b>から、単独の行に書く<br>`@" … "@` なら、`$変数` が展開される(bash の `<<EOF`) | - | - | - |
| `$env:` | 環境変数の値を取り出す(`$env:名前`) | 一覧は `Get-ChildItem Env:`<br>この PowerShell の中だけ変更される(`$env:Path += ';C:\tools'`)<br>変数名は、大文字・小文字を区別しない | `$env:USERPROFILE` | - | Get-ChildItem |
| `$env:Path -split ';'` | `Path`(コマンドを探すフォルダ)を、1行に1つずつ表示する | Windows の区切りは `;`(Linux の `$PATH` は `:`)<br>PowerShell 7 の Linux・macOS では、区切りが `:` になる | - | - | - |
| `$PSScriptRoot` | 実行中のスクリプトがある、フォルダのパス | ps1 ファイルの中だけで使える(手で入力した場合は空)<br>スクリプトと同じフォルダのファイルを読むときに使う(`Join-Path $PSScriptRoot 'a.txt'`) | - | - | Join-Path |
| `@( )` | 配列を作る | `1, 2, 3` のように、`,` で区切るだけでも作れる<br>`$a[0]` が先頭(0 始まり)、`$a[-1]` が末尾<br>`$a.Count` が要素の数 | `$a = @(1, 2, 3)` | - | - |
| `@{ }` | ハッシュテーブル(キーと値の組)を作る | `$h = @{ name = 'a'; id = 1 }`、`$h['name']` か `$h.name` で値を取り出す<br>キーの区切りは `;`(改行でもよい)<br>`Select-Object` の計算プロパティにも使う | - | - | Select-Object |
| `[int]` | 型変換(キャスト): 値を指定した型にする | `[int]'42'`、`[string]42`、`[datetime]'2026-12-16'` など<br>変数に付けると、その型に固定される(`[int]$x = 5`) | `[int]'42' + 1` | - | - |
| `-join` | 配列の要素を、区切り文字でつないで、1つの文字列にする | bash の `paste -sd,` に近い<br>左が配列、右が区切り | `1, 2, 3 -join ','` | - | - |
| `-split` | 文字列を、区切りで分けて、配列にする | 区切りは正規表現(`-split '\s+'` なら、空白で分ける)<br>bash の `cut`・`awk -F` に近い | `'a,b,c' -split ','` | - | - |
| `-replace` | 文字列の、正規表現に合う部分を、置き換える | 正規表現を使う(`.` などは特別な意味になる)<br>大文字・小文字を区別しない(区別するときは `-creplace`)<br>置き換えるだけで、元の変数・ファイルは変わらない(bash の `sed 's/…/…/'`) | `'a-b' -replace '-', '_'` | - | - |
| `-f` | 書式指定: `{0}` `{1}` の位置に、値をはめ込んで文字列にする | `{0:N2}` は小数点以下2桁、`{0:yyyy-MM-dd}` は日付の書式<br>左が書式の文字列、右が値(複数のときは `,` で区切る) | `'{0:N2} GB' -f 3.14159` | - | - |

### 計算・出力

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `10 / 3` | 計算: 式をそのまま入力すると、計算結果が表示される | `bc` は不要(`+` `-` `*` `/` `%` と、`( )` が使える)<br>割り切れない割り算は、自動で小数になる(bash のように整数になることはない) | `(1 + 2) * 3` | - | - |
| `[math]::Round([数値], [桁数])` | 四捨五入する | `.5` は、偶数に丸められる(`[math]::Round(2.5)` は `2`、`[math]::Round(3.5)` は `4`)<br>切り捨ては `[math]::Floor()`、切り上げは `[math]::Ceiling()` | `[math]::Round(3.14159, 2)` | - | - |
| `1KB` `1MB` `1GB` | サイズの単位を、そのまま数値として使える | `1KB` は `1024`、`1MB` は `1048576`(1024 ごと)<br>`$bytes / 1GB` のように、バイトから GB に換算できる | `4096 / 1MB` | - | - |
| `Write-Output` | 値を、出力(パイプに流れるもの)として出す | `echo` の別名<br>変数・式だけを書いたときも、同じ働き<br>パイプで、次のコマンドに渡せる | - | - | Write-Output |
| `Write-Host` | 文字列を、画面に表示する | パイプには流れない(次のコマンドに渡せない)<br>`-ForegroundColor Green` のように、色を付けられる | - | - | Write-Host |
| `Read-Host` | キーボードから、1行の入力を受け取る | `-AsSecureString` なら、入力中の文字が表示されない(パスワード用)<br>`$name = Read-Host '名前'` のように、変数に入れる | - | - | Read-Host |

### 制御構文

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `if` | 条件によって処理を分ける | 条件は `( )`、処理は `{ }` で囲む(省略できない)<br>条件には、比較演算子(`-eq` など)を使う | - | - | if |
| `foreach` | 並びの要素を1つずつ取り出して、処理を繰り返す | `foreach ($x in ...) { }` の形(パイプの途中では使えない)<br>パイプでつなぐときは `ForEach-Object` を使う | - | - | foreach |
| `for` | 回数を決めて、処理を繰り返す | `for (初期値; 条件; 更新) { }` の形<br>`$i++` で 1 増える | - | - | for |
| `while` | 条件が真の間、処理を繰り返す | 止めるときは `Ctrl+C`<br>最初に必ず1回実行するときは `do { } while ( )` | - | - | while |
| `switch` | 値によって、処理を分ける | 一致した項目は、すべて実行される(止めるときは `break`)<br>文字列は、大文字・小文字を区別しない | - | - | switch |
| `try` | エラーが起きたときの処理を、`catch` に書く | エラーを捕まえるには、`-ErrorAction Stop` が必要なことが多い<br>`catch` の中では、`$_` がエラーの情報になる | - | - | try |
| `function` | 処理に名前を付けて、まとめる(関数) | 引数は `param( )` で受け取る<br>使うときは、名前を書くだけ(引数は `,` ではなく空白で区切る) | - | - | function |

## ファイル・フォルダ

### 一覧・検索

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `ls` | ファイル・フォルダの一覧を表示する(`Get-ChildItem` の別名) | bash の `-l` `-a` などは使えない(隠しファイルは `-Force`) | - | - | ls |
| `Get-ChildItem -Recurse -Filter *.log -ErrorAction SilentlyContinue` | 今いるフォルダの下から、`.log` のファイルを、すべて探す(bash の `find . -name '*.log'`) | `-ErrorAction SilentlyContinue` で、権限のないフォルダのエラーを隠す(`find` の `2>/dev/null`)<br>`-Filter` は高速、`-Include` はパスの後ろに `\*` が必要なことがある | - | - | Get-ChildItem |
| `Get-ChildItem -Recurse -File \| Where-Object { $_.Length -gt 100MB }` | 今いるフォルダの下から、100MB より大きいファイルを探す | `Length` はバイト数(`MB` `GB` が使える)<br>`find -size +100M` に当たる | - | - | Get-ChildItem, Where-Object |
| `Get-ChildItem -Recurse -File \| Where-Object { $_.LastWriteTime -gt (Get-Date).AddDays(-1) }` | 今いるフォルダの下から、1日以内に更新されたファイルを探す | `LastWriteTime` は更新日時<br>`find -mtime -1` に当たる | - | - | Get-ChildItem, Get-Date, Where-Object |
| `Get-Item` | ファイル・フォルダ1つの情報を取得する | `Get-ChildItem` と違い、フォルダの中身は出さない<br>`(Get-Item [ファイル]).Length` でバイト数、`.LastWriteTime` で更新日時 | - | - | Get-Item |
| `Test-Path` | ファイル・フォルダが、存在するか調べる(`True` / `False`) | 存在しなくてもエラーにならない<br>`-PathType Leaf` はファイルだけ、`-PathType Container` はフォルダだけ | `Test-Path C:\Windows` | - | Test-Path |
| `Get-FileHash` | ファイルのハッシュ値(チェックサム)を計算する | 既定は `SHA256`(`-Algorithm MD5` なども指定できる)<br>`sha256sum` に当たる | - | - | Get-FileHash |

### 作成・コピー・移動・削除

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Set-Location` | 今いるフォルダ(カレントディレクトリ)を移動する | 別名は `cd` `sl` `chdir`<br>ほかのドライブへは、`cd D:\` のように書く(ドライブの文字だけでは移動できない場合がある)<br>`cd -` で、ひとつ前の場所に戻れる(PowerShell 6.2 以降) | - | - | Set-Location |
| `Get-Location` | 今いるフォルダの場所を、フルパスで表示する | 別名は `pwd` `gl`<br>`$PWD` でも、同じ場所を取り出せる | - | - | Get-Location |
| `Copy-Item` | ファイル・フォルダをコピーする | 別名は `cp` `copy`<br>フォルダの中身までコピーするには `-Recurse` が必要<br>コピー先に同名のファイルがあると、確認なしで上書きされる(`-WhatIf` で事前に確認できる) | - | - | Copy-Item |
| `Move-Item` | ファイル・フォルダを移動する | 別名は `mv` `move`<br>移動先に同名のファイルがあるとエラーになる(上書きは `-Force`)<br>名前だけ変えるなら `Rename-Item` | - | - | Move-Item |
| `Rename-Item` | ファイル・フォルダの名前を変える | 別名は `ren` `rni`<br>`-NewName` には、パスではなく新しい名前だけを書く | `Rename-Item a.txt b.txt` | - | Rename-Item |
| `New-Item -ItemType Directory -Path [フォルダ]` | フォルダを作る | 別名の `mkdir` `md` でも作れる<br>途中のフォルダも、まとめて作られる<br>すでにあるときはエラー(エラーなしにするなら `-Force`) | - | - | New-Item |
| `New-Item [ファイル名] -ItemType File` | 空のファイルを作る(bash の `touch` に近い) | すでにあるときはエラー<br><b>`-Force` を付けると、既存のファイルの中身が空になる</b>(消える) | - | - | New-Item |
| `(Get-Item [ファイル]).LastWriteTime = Get-Date` | ファイルの更新日時を、今にする(bash の `touch` で既存のファイルを更新する場合) | ファイルがないとエラー<br>`CreationTime`(作成日時)も、同じ書き方で変えられる | - | - | Get-Item, Get-Date |
| `Remove-Item` | ファイル・フォルダを削除する(ゴミ箱には入らない) | 別名は `rm` `del` `rd` `ri`<br>すぐに消え、元に戻せない(先に `-WhatIf` で、対象を確認する)<br>中身のあるフォルダは、`-Recurse` が必要<br>`Remove-Item "$変数\*" -Recurse` で変数が空だと、`\*`(今のドライブの直下)を消そうとする | - | - | Remove-Item |
| `Compress-Archive` | ファイル・フォルダを、zip に圧縮する | `-Path` に、まとめるものを指定する<br>すでに zip があるとエラー(`-Force` で上書き、`-Update` で追加) | - | - | Compress-Archive |
| `Expand-Archive` | zip を、展開する | `-DestinationPath` は、展開先のフォルダ<br>すでに同名のファイルがあるとエラー(`-Force` で上書き) | - | - | Expand-Archive |

### テキスト処理

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-Content` | ファイルの内容を表示する(bash の `cat`) | 別名は `cat` `gc` `type`<br>1行ずつの文字列の配列として読む(1つの文字列にするなら `-Raw`)<br><b>Windows PowerShell 5.1 は BOM なしの UTF-8 を ANSI(日本語環境では Shift_JIS)として読むので、文字化けしたら `-Encoding UTF8` を付ける</b><br>PowerShell 7 は UTF-8 が既定 | - | - | Get-Content |
| `Get-Content [ファイル] -TotalCount 10` | ファイルの先頭10行を表示する(bash の `head -n 10`) | `-First 10` `-Head 10` でも同じ<br>大きなファイルでも、先頭だけを読むので速い | - | - | Get-Content |
| `Get-Content [ファイル] -Tail 10` | ファイルの末尾10行を表示する(bash の `tail -n 10`) | 末尾を監視し続けるときは、`-Wait` を付ける | - | - | Get-Content |
| `Get-Content [ファイル] -Tail 10 -Wait` | ファイルの末尾を表示し、追記された行を表示し続ける(bash の `tail -f`) | 止めるときは `Ctrl+C` | - | - | Get-Content |
| `Select-String` | 条件に合う行だけを取り出す(bash の `grep`) | 既定で、<b>大文字・小文字を区別しない</b>(区別するときは `-CaseSensitive`)<br>検索する文字列は、正規表現(そのままの文字列なら `-SimpleMatch`)<br>結果は、ファイル名・行番号・行を持ったオブジェクト | - | - | Select-String |
| `Get-ChildItem -Recurse -Filter *.log \| Select-String 'ERROR'` | 今いるフォルダの下の `.log` から、`ERROR` を含む行を探す(bash の `grep -r`) | ファイル名・行番号つきで表示される<br>文字コードで文字化けするときは、`Select-String -Encoding UTF8` | - | - | Get-ChildItem, Select-String |
| `Get-Content [ファイル] \| Measure-Object -Line -Word -Character` | 行数・単語数・文字数を数える(bash の `wc`) | 行数だけなら `(Get-Content [ファイル]).Count`(`-Line` は空行を数えない場合がある)<br>バイト数は `(Get-Item [ファイル]).Length` | - | - | Get-Content, Measure-Object |
| `Sort-Object` | 並べ替える(bash の `sort`) | 数値は、数値として並べ替わる(`10` が `9` の後ろ)<br>`-Descending` で降順、`-Unique` で重複なし(`sort -u`)<br>プロパティで並べ替えるときは、プロパティ名を指定する(`Sort-Object CPU`) | - | - | Sort-Object |
| `Group-Object` | 同じ値ごとに、まとめて数える(bash の `sort \| uniq -c`) | `Count`(個数)と `Name`(値)を持つ<br>多い順にするなら、`Sort-Object Count -Descending` をつなぐ | `Get-Content a.txt \| Group-Object \| Sort-Object Count -Descending` | - | Group-Object, Sort-Object |
| `(Get-Content [ファイル]) -replace '[元の文字列]', '[新しい文字列]'` | ファイルの内容の、文字列を置き換えて表示する(bash の `sed 's/…/…/'`) | ファイルは変わらない(書き換えるときは、`\| Set-Content [ファイル]` をつなぐ)<br>`( )` で囲むと、先にファイルを読み切るので、同じファイルに書き戻せる<br>元の文字コードに注意(`Get-Content` の備考を参照) | - | - | Get-Content, Set-Content |
| `Get-Content [ファイル] \| ForEach-Object { ($_ -split '\s+')[0] }` | 各行を空白で分けて、1列目を取り出す(bash の `awk '{print $1}'`) | 添字は 0 始まり(`awk` の `$1` は `[0]`)<br>行頭に空白があると、最初に空の要素ができる(`$_.Trim()` で除ける) | - | - | Get-Content, ForEach-Object |
| `Tee-Object` | 入力を、画面(次のコマンド)に流しながら、ファイルにも書き込む(bash の `tee`) | `-FilePath [ファイル]` で書き込み先を指定する(PowerShell 5.1 は `-FilePath` が必須ではなく、位置で指定できる)<br>`-Append` で追記(なければ上書き)<br>`-Variable [名前]` で、変数にも入れられる | - | - | Tee-Object |
| `Out-File` | 入力を、ファイルに書き込む(`>` に当たる) | `-Append` で追記<br>`-Encoding` で文字コードを指定する<br>Windows PowerShell 5.1 は、既定が UTF-16 LE(PowerShell 7 は UTF-8) | - | - | Out-File |
| `Set-Content` | ファイルに、文字列を書き込む(ファイルがあれば上書き) | `Out-File` と違い、文字列の行を、そのまま書く<br>`-NoNewline` で、末尾の改行を付けない<br>Windows PowerShell 5.1 の既定の文字コードは ANSI(`-Encoding UTF8` は BOM つきになる) | - | - | Set-Content |
| `Add-Content` | ファイルの末尾に、文字列を追記する | ファイルがなければ作る<br>`>>` と似ているが、文字コードの既定は `Set-Content` と同じ | - | - | Add-Content |
| `Get-Content [ファイル] \| Out-Host -Paging` | 1画面ずつ表示する(bash の `less`) | `q` で終了<br>PowerShell ISE では使えない<br>`more` でも、同様に1画面ずつ表示できる | - | - | Get-Content, Out-Host |
| `[IO.File]::WriteAllText('[出力ファイル]', [IO.File]::ReadAllText('[入力ファイル]', [Text.Encoding]::GetEncoding(932)), (New-Object Text.UTF8Encoding $false))` | ファイルの文字コードを、Shift_JIS から UTF-8(BOM なし)に変換する(bash の `iconv -f SHIFT_JIS -t UTF-8`) | `932` が Shift_JIS(CP932)のコードページ番号<br>入力と出力は、別のファイルにする<br>PowerShell 7 なら、`Get-Content -Encoding 932` のように、番号で指定することもできる | - | - | - |
| `(Get-Content [ファイル] -Raw) -replace '\r\n', [string][char]10 \| Set-Content [ファイル] -NoNewline` | 改行コードを、CRLF から LF に変換する(bash の `dos2unix`) | 元のファイルを、直接書き換える(先にコピーを取るとよい)<br>文字コードは、元と同じになるとは限らない(`-Encoding` で指定する)<br>`[char]10` が LF | - | - | Get-Content, Set-Content |

### オブジェクト処理

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-CimInstance` | CIM(Windows の管理情報)からハードウェア・OSの情報を取得する | PowerShell で実行 | - | - | Get-CimInstance |
| `Select-Object` | オブジェクトの、必要なプロパティ・行だけを取り出す | PowerShell で実行 | - | - | Select-Object |
| `Where-Object` | パイプで渡されたオブジェクトのうち、条件に合うものだけを取り出す | PowerShell で実行<br>条件は、`$_` と比較演算子で書く | - | - | Where-Object |
| `ForEach-Object` | パイプで渡されたオブジェクトを、1つずつ処理する | 別名は `%`<br>`{ }` の中で、`$_` が処理中のオブジェクト<br>`foreach`(構文)と違い、パイプの途中で使える | - | - | ForEach-Object |
| `Measure-Object` | 数・合計・平均・最大・最小を求める | `-Property [プロパティ名]` と、`-Sum` `-Average` `-Maximum` `-Minimum` を組み合わせる<br>何も付けないと、個数(`Count`)だけ | - | - | Measure-Object |
| `Format-Table` | 表の形で表示する | 別名は `ft`<br>`-AutoSize` で、列の幅が内容に合う<br>表示用なので、後ろにほかのコマンドをつなげない(最後に置く) | - | - | Format-Table |
| `Format-List` | 1項目ずつ、縦に並べて表示する | 別名は `fl`<br>`Format-List *` で、すべてのプロパティが見られる<br>表示用なので、最後に置く | - | - | Format-List |
| `Out-GridView` | 並べ替え・絞り込みができる、別ウィンドウの表で表示する | Windows のみ(PowerShell 7 では、別途モジュールが必要な場合がある)<br>GUI のため、リモート接続・ssh では使えない | - | - | Out-GridView |
| `Export-Csv` | オブジェクトを、CSV ファイルに書き出す | `-NoTypeInformation` は、PowerShell 5.1 で先頭の型の行を付けないために必要(7 では不要)<br>Excel で開くなら、`-Encoding UTF8` | - | - | Export-Csv |
| `ConvertTo-Json` | オブジェクトを、JSON の文字列にする | 深い入れ子は、`-Depth` を大きくしないと途中で省略される(既定は 2)<br>逆は `ConvertFrom-Json` | - | - | ConvertTo-Json |
| `Start-Job` | コマンドを、バックグラウンドのジョブとして実行する(bash の `&`) | 結果は `Receive-Job`、一覧は `Get-Job`、止めるのは `Stop-Job`<br>PowerShell 7 は、コマンドの末尾に `&` を付けても同じ | - | - | Start-Job |

### ユーザー・権限

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `whoami` | いまのユーザー名を表示する | `whoami /groups` で所属グループ、`/priv` で権限<br>`$env:USERNAME` でも取り出せる | - | - | - |
| `([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)` | 管理者として実行しているか確認する(`True` なら管理者) | Windows のみ<br>管理者でないと、ファイアウォールの変更などが失敗する | - | - | - |
| `Start-Process powershell -Verb RunAs` | 管理者として、新しい PowerShell を開く(bash の `sudo -i` に近い) | UAC の確認が出る<br>今のウィンドウのまま昇格することはできない(`sudo` のように、1コマンドだけを昇格できない)<br>Windows 11 24H2 以降は、設定で有効にすると `sudo` も使える | - | - | Start-Process |
| `Get-LocalUser` | このコンピューターのローカルユーザーを一覧表示する | `Enabled` が有効かどうか<br>Windows のみ(ドメインのユーザーは対象外) | - | - | Get-LocalUser |
| `New-LocalUser` | ローカルユーザーを追加する(bash の `useradd`) | 管理者として実行した PowerShell が必要<br>`-Password` には、文字列ではなく `SecureString` を渡す(`Read-Host -AsSecureString`)<br>グループへの追加は、別に `Add-LocalGroupMember` が必要 | - | - | New-LocalUser |
| `Remove-LocalUser` | ローカルユーザーを削除する(bash の `userdel`) | 管理者として実行した PowerShell が必要<br>ホームフォルダ(`C:\Users\[名前]`)は、削除されずに残る<br>無効にするだけなら `Disable-LocalUser` | - | - | Remove-LocalUser |
| `Set-LocalUser` | ローカルユーザーの設定(パスワード・説明など)を変更する(bash の `passwd`・`usermod` の一部) | 管理者として実行した PowerShell が必要<br>パスワードは `-Password (Read-Host -AsSecureString)` で入力する(画面に表示されない)<br>自分のパスワードの変更は `net user [名前] *` でもできる | - | - | Set-LocalUser, Read-Host |
| `Add-LocalGroupMember` | ユーザーを、グループに追加する(bash の `usermod -aG`) | 管理者として実行した PowerShell が必要<br>`-Group` はグループ名(`Administrators` `Users` など)、`-Member` はユーザー名<br>確認は `Get-LocalGroupMember -Group [グループ名]` | - | - | Add-LocalGroupMember, Get-LocalGroupMember |
| `icacls` | ファイル・フォルダのアクセス権を、表示・変更する(bash の `chmod`・`chown` に近い) | 外部プログラム(PowerShell のコマンドレットではない)<br>引用符で囲まないと、`( )` が PowerShell に解釈されることがある<br>`icacls * /reset /t` のような、まとめての変更は慎重に | - | - | - |
| `Get-Acl` | ファイル・フォルダの、所有者・アクセス権を取得する | `(Get-Acl [パス]).Owner` が所有者<br>`(Get-Acl [パス]).Access` がアクセス権の一覧<br>変更は `Set-Acl` | - | - | Get-Acl |
| `takeown /f [パス]` | ファイル・フォルダの所有者を、自分にする | 管理者として実行した PowerShell が必要<br>フォルダの中身まで変えるには、`/r /d y` を付ける<br>所有者を別のユーザーにするなら、`icacls [パス] /setowner [ユーザー]` | - | - | - |

## システム

### 概要

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `$env:PROCESSOR_ARCHITECTURE` | CPUのアーキテクチャ(`AMD64`・`ARM64`・`x86` など)を表示する | bash の `arch` に当たる<br>32ビット版の PowerShell は、64ビットの Windows でも `x86` と表示される<br>OS が64ビットかは `[Environment]::Is64BitOperatingSystem` | `$env:PROCESSOR_ARCHITECTURE` | - | - |
| `hostname` | コンピューター名を表示する | `$env:COMPUTERNAME` でも取り出せる | `hostname` | - | - |
| `Get-ComputerInfo` | コンピューター・OS・BIOS などの情報を、まとめて取得する | 実行に数秒かかる<br>項目が多いので、`-Property [項目名]` で絞る(`-Property OsName, OsVersion`)<br>PowerShell 7 では Windows のみ | - | - | Get-ComputerInfo |
| `systeminfo` | OS・ハードウェア・修正プログラム・ネットワークなどの情報を表示する | 外部プログラム<br>表示までに数秒かかる<br>日本語環境では、項目名が日本語になる | - | - | - |
| `Get-CimInstance Win32_ComputerSystem \| Select-Object Manufacturer, Model, TotalPhysicalMemory` | メーカー・機種名・メモリの総量を表示する | `TotalPhysicalMemory` はバイト(`/ 1GB` で GB)<br>仮想マシンでは、メーカーが仮想化ソフトの名前になる | - | - | Get-CimInstance, Select-Object |
| `Get-CimInstance Win32_BIOS \| Select-Object Manufacturer, SMBIOSBIOSVersion, SerialNumber` | BIOS のメーカー・バージョン・シリアル番号を表示する | 機種によっては、シリアル番号が空・ダミーの値になる | - | - | Get-CimInstance, Select-Object |
| `Get-Date` | 今の日時を表示する(bash の `date`) | `-Format 'yyyy-MM-dd HH:mm:ss'` で、書式を指定できる<br>`(Get-Date).AddDays(-1)` で、1日前 | `Get-Date -Format 'yyyy-MM-dd HH:mm:ss'` | - | Get-Date |
| `Get-Uptime` | OS を起動してから、経過した時間を表示する(bash の `uptime`) | PowerShell 7 以降のみ<br>5.1 では、下の `Win32_OperatingSystem` を使う | - | - | Get-Uptime |
| `(Get-Date) - (Get-CimInstance Win32_OperatingSystem).LastBootUpTime` | OS を起動してから、経過した時間を表示する(Windows PowerShell 5.1 でも使える) | `LastBootUpTime` が、最後に起動した日時<br>高速スタートアップが有効だと、シャットダウンしても、起動した日時が更新されないことがある | - | - | Get-Date, Get-CimInstance |

### OS

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-CimInstance Win32_OperatingSystem \| Select-Object Caption, Version, BuildNumber, OSArchitecture` | OSの確認(名前・バージョン・ビルド番号・ビット数) | bash の `lsb_release` と `uname -r` に当たる<br>Windows 11 でも `Version` は `10.0.…` で、ビルド番号が `22000` 以上なら Windows 11 | - | - | Get-CimInstance, Select-Object |
| `[Environment]::OSVersion` | OS のバージョンを、.NET から取得する | `Version` は `Win32_OperatingSystem` と同じ形式(`10.0.…`)<br>Windows 以外では、それぞれの OS の情報になる | - | - | - |
| `winver` | OS のバージョンを、ウィンドウで表示する | GUI(ウィンドウ)が開く | - | - | - |

## CPU

### CPU情報

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-CimInstance Win32_Processor \| Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed, L2CacheSize, L3CacheSize` | CPUの構成(名前・コア数・論理プロセッサ数・最大周波数・キャッシュ)を表示する | bash の `lscpu` に当たる<br>キャッシュの単位は KB、周波数の単位は MHz<br>CPU が複数あるときは、1つずつ行が出る | - | - | Get-CimInstance, Select-Object |
| `Get-CimInstance Win32_Processor \| Select-Object -ExpandProperty Name` | CPU名取得 | 名前の末尾に、空白が付くことがある(`.Trim()` で除ける)<br>CPU が複数あるときは、複数行が出る | - | - | Get-CimInstance, Select-Object |
| `$env:NUMBER_OF_PROCESSORS` | 論理プロセッサの数を表示する | bash の `nproc` に当たる | `$env:NUMBER_OF_PROCESSORS` | - | - |

### 周波数

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-CimInstance Win32_Processor \| Select-Object -ExpandProperty CurrentClockSpeed` | 現在のCPU周波数 [MHz] | PowerShell で実行<br>機種によっては、実際の周波数ではなく、定格に近い値のまま変わらないことがある | - | - | Get-CimInstance, Select-Object |
| `Get-CimInstance Win32_Processor \| Select-Object -ExpandProperty MaxClockSpeed` | CPUの最大(定格)周波数 [MHz] | PowerShell で実行<br>ターボブーストなどで、実際にはこれを超えることがある | - | - | Get-CimInstance, Select-Object |
| `(Get-CimInstance Win32_Processor).CurrentClockSpeed / 1000` | 現在のCPU周波数 [GHz] | CPU が1つのときだけ使える(複数あると、配列を割れずにエラー)<br>`MHz` を 1000 で割る | - | - | Get-CimInstance |
| `(Get-Counter '\Processor Information(_Total)\% Processor Performance').CounterSamples.CookedValue` | 定格に対する、現在の周波数の割合 [%] | 最大周波数を掛けると、実際の周波数の目安になる(`MaxClockSpeed * この値 / 100`)<br>ターボブーストで、100 を超えることがある<br>日本語版 Windows では、カウンタ名が日本語になっている場合がある(`Get-Counter -ListSet *` で名前を確認する) | - | - | Get-Counter |

### 温度

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature \| Select-Object InstanceName, CurrentTemperature` | ACPI の温度センサーの値を取得する(単位は 1/10 ケルビン) | 管理者として実行した PowerShell が必要<br>CPU のコアの温度ではなく、本体のサーマルゾーンの値<br>機種によっては、取得できない・実際と違う値になる(正確に測るなら HWiNFO や LibreHardwareMonitor などを使う) | - | - | Get-CimInstance, Select-Object |
| `Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature \| ForEach-Object { [math]::Round($_.CurrentTemperature / 10 - 273.15, 1) }` | ACPI の温度センサーの値を、摂氏 [℃] で表示する | 管理者として実行した PowerShell が必要<br>1/10 ケルビンを 10 で割り、`273.15` を引くと、摂氏になる | - | - | Get-CimInstance, ForEach-Object |

### 負荷

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `(Get-CimInstance Win32_Processor).LoadPercentage` | CPU使用率 [%](直近の平均) | CPU が複数あるときは、複数の値が出る<br>1秒前後の平均なので、瞬間の値とは少し違う | - | - | Get-CimInstance |
| `Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'" \| Select-Object -ExpandProperty PercentProcessorTime` | CPU使用率 [%](全体) | 日本語版 Windows でも、クラス名・プロパティ名は英語のまま使える<br>`Name='0'` などで、論理プロセッサごとの値も取れる | - | - | Get-CimInstance, Select-Object |
| `Get-Counter '\Processor(_Total)\% Processor Time'` | CPU使用率を、パフォーマンスカウンターで取得する | 日本語版 Windows では、カウンタ名が日本語になっている場合がある(`Get-Counter -ListSet Processor` で名前を確認する)<br>`-Continuous` で続けて取得、`-SampleInterval 2 -MaxSamples 5` で、2秒ごとに5回 | - | - | Get-Counter |
| `(Get-CimInstance Win32_PerfFormattedData_PerfOS_System).ProcessorQueueLength` | CPU の順番を待っているスレッドの数 | bash の 平均負荷(`/proc/loadavg`)に近い指標<br>コア数より、かなり大きい状態が続くと、CPU が足りていない | - | - | Get-CimInstance |

## メモリ

### メモリ・スワップ

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-CimInstance Win32_OperatingSystem \| Select-Object TotalVisibleMemorySize, FreePhysicalMemory` | メモリ使用量の確認(総量・空き) | bash の `free` に当たる<br>単位は KB(`/ 1MB` で GB になる)<br>空き(`FreePhysicalMemory`)には、キャッシュとして使われている分は含まれない | - | - | Get-CimInstance, Select-Object |
| `$os = Get-CimInstance Win32_OperatingSystem; [math]::Round(($os.TotalVisibleMemorySize - $os.FreePhysicalMemory) / $os.TotalVisibleMemorySize * 100, 1)` | メモリ使用率 [%] | `;` で、2つのコマンドを続けて実行している<br>`$os` に取得した結果を入れて、2回使っている | - | - | Get-CimInstance |
| `Get-CimInstance Win32_PhysicalMemory \| Select-Object BankLabel, Capacity, Speed, Manufacturer, PartNumber` | メモリモジュール(スロットごと)の容量・速度・型番を表示する | `Capacity` はバイト(`/ 1GB` で GB)<br>`Speed` は MHz | - | - | Get-CimInstance, Select-Object |
| `Get-CimInstance Win32_PageFileUsage \| Select-Object Name, AllocatedBaseSize, CurrentUsage, PeakUsage` | ページファイル(スワップに当たる)の使用状況 | bash の `swapon --show` に当たる<br>単位は MB<br>ページファイルがない設定のときは、何も出ない | - | - | Get-CimInstance, Select-Object |

## ストレージ

### ディスク

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-PSDrive -PSProvider FileSystem` | ドライブごとの、使用量・空き容量を表示する | bash の `df` に当たる<br>`Used` `Free` はバイト(PowerShell 7 では GB で表示される)<br>ネットワークドライブも含まれる | - | - | Get-PSDrive |
| `Get-Volume` | ボリューム(ドライブ文字・ラベル・ファイルシステム・容量・空き)を一覧表示する | `df` に、ファイルシステムの種類(`FSTYPE`)を足したようなもの<br>`SizeRemaining` が空き容量、`Size` が総容量(バイト) | - | - | Get-Volume |
| `Get-Volume \| Select-Object DriveLetter, FileSystemLabel, FileSystem, @{N='Size[GB]'; E={[math]::Round($_.Size / 1GB, 1)}}, @{N='Free[GB]'; E={[math]::Round($_.SizeRemaining / 1GB, 1)}}` | ボリュームの一覧を、容量・空きを GB にして表示する | `@{N=名前; E={式}}` は、計算プロパティ(名前と、計算の式を指定する)<br>ドライブ文字のないボリュームは、`DriveLetter` が空 | - | - | Get-Volume, Select-Object |
| `Get-Disk` | 物理ディスク(番号・名前・サイズ・パーティションスタイル)を一覧表示する | bash の `lsblk` に当たる<br>環境によっては、管理者として実行した PowerShell が必要<br>`PartitionStyle` は `GPT` か `MBR` | - | - | Get-Disk |
| `Get-Partition` | パーティションの一覧(ディスク番号・ドライブ文字・サイズ)を表示する | `-DiskNumber [番号]` で、ディスクを絞る<br>環境によっては、管理者として実行した PowerShell が必要 | - | - | Get-Partition |
| `Get-PhysicalDisk` | 物理ディスクの種類(SSD・HDD)・健康状態・サイズを表示する | `MediaType` が `SSD` か `HDD`、`HealthStatus` が状態<br>環境によっては、管理者として実行した PowerShell が必要 | - | - | Get-PhysicalDisk |

## デバイス

### USB

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-PnpDevice` | PnP(プラグアンドプレイ)デバイスの一覧を取得する | PowerShell で実行<br>`-PresentOnly` を付けないと、過去に接続して今は外したデバイスも出る | - | - | Get-PnpDevice |
| `Get-PnpDevice -PresentOnly \| Where-Object { $_.InstanceId -match '^USB' }` | 現在接続中のデバイスのうち、InstanceId が `USB` で始まるもの(USB デバイス)だけを一覧表示する | PowerShell で実行<br>Linux の `lsusb` に近い<br>`^USB` は `USBSTOR\…`(USB ストレージ)にも一致する | - | - | Get-PnpDevice, Where-Object |

### PCI・その他

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-PnpDevice -PresentOnly \| Where-Object { $_.InstanceId -match '^PCI' }` | 現在接続中のデバイスのうち、PCI のもの(GPU・NIC など)を一覧表示する | Linux の `lspci` に近い<br>`-Class Display`(GPU)・`-Class Net`(NIC)で、種類を絞れる | - | - | Get-PnpDevice, Where-Object |
| `Get-CimInstance Win32_VideoController \| Select-Object Name, DriverVersion, VideoProcessor` | GPU(ビデオカード)の名前・ドライバのバージョンを表示する | `AdapterRAM` は、4GB を超えると正しい値にならない(専用メモリの確認はタスクマネージャーなどで行う) | - | - | Get-CimInstance, Select-Object |
| `Get-PnpDevice -PresentOnly -Status Error` | 問題のある(エラー状態の)デバイスだけを表示する | `Status` は `OK` `Error` `Unknown` `Degraded` など<br>エラーのコードは、`Get-PnpDeviceProperty` や、デバイスマネージャーで確認する | - | - | Get-PnpDevice |

## ネットワーク

### インターフェース

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-NetAdapter` | ネットワークアダプター(NIC)の一覧・状態・速度・MACアドレスを表示する | bash の `ip link` に当たる<br>`-Physical` で、物理アダプターだけに絞る<br>`Status` が `Up` なら、接続中 | - | - | Get-NetAdapter |
| `Get-NetAdapter -Name [インターフェース名] \| Format-List *` | [インターフェース名]の詳細(ドライバ・速度・MACアドレスなど)を表示する | bash の `ethtool` に近い<br>インターフェース名は、`Get-NetAdapter` で確認する(`Ethernet` `Wi-Fi` など) | - | - | Get-NetAdapter, Format-List |
| `Get-NetIPAddress` | IP アドレスの一覧(インターフェースごと)を表示する | bash の `ip addr` に当たる<br>`-AddressFamily IPv4` で、IPv4 だけに絞る<br>`PrefixLength` が、サブネットマスクの長さ(`24` なら `255.255.255.0`) | `Get-NetIPAddress -AddressFamily IPv4 \| Select-Object InterfaceAlias, IPAddress, PrefixLength` | - | Get-NetIPAddress, Select-Object |
| `Get-NetIPConfiguration` | IP アドレス・ゲートウェイ・DNS サーバーを、インターフェースごとにまとめて表示する | `ipconfig` に近い(詳細は `ipconfig /all`)<br>接続中のインターフェースだけが出る | - | - | Get-NetIPConfiguration |
| `Get-NetRoute` | ルーティングテーブル(経路)を表示する | bash の `ip route` に当たる<br>`-DestinationPrefix 0.0.0.0/0` で、デフォルトゲートウェイ(`NextHop`)がわかる | `Get-NetRoute -DestinationPrefix 0.0.0.0/0` | - | Get-NetRoute |
| `Get-NetAdapterStatistics` | アダプターごとの、送受信の統計(バイト数・パケット数)を表示する | bash の `cat /proc/net/dev` に当たる<br>`ReceivedBytes` `SentBytes` などの値は、起動してからの累計 | - | - | Get-NetAdapterStatistics |
| `Get-NetNeighbor` | ARP テーブル(IP アドレスと MAC アドレスの対応)を表示する | bash の `cat /proc/net/arp` に当たる<br>`-AddressFamily IPv4` で IPv4 だけに絞る<br>`arp -a` でも確認できる | - | - | Get-NetNeighbor |
| `Resolve-DnsName [ドメイン名]` | ドメイン名から、IP アドレスなどの DNS の情報を調べる | `nslookup` や `dig` に当たる<br>`-Type MX` のように、レコードの種類を指定できる<br>`-Server [DNSサーバー]` で、問い合わせ先を指定できる | - | - | Resolve-DnsName |
| `Get-DnsClientServerAddress` | 使っている DNS サーバーの設定を、インターフェースごとに表示する | `-AddressFamily IPv4` で IPv4 に絞る<br>ほかに、`ipconfig /all` でも確認できる | - | - | Get-DnsClientServerAddress |

### 疎通確認

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Test-NetConnection` | 相手への疎通(ping・ポートへの接続・経路)を確認する | PowerShell で実行<br>`tnc` は別名 | - | - | Test-NetConnection |
| `Test-NetConnection -ComputerName [IPアドレス/ドメイン名] -port [ポート番号]` | 指定した相手の、指定したポートに TCP で接続できるか調べる | PowerShell で実行<br>`TcpTestSucceeded` が `True` なら接続できた<br>相手のファイアウォールで ping(ICMP)を止めていると、`PingSucceeded` が `False` でも接続できることがある | - | - | Test-NetConnection |
| `Test-NetConnection [IPアドレス/ドメイン名] -TraceRoute` | 相手までの経路(通過するルーター)を調べる | `tracert` に当たる(bash の `traceroute`)<br>`TraceRoute` の欄に、通過した順に IP アドレスが出る | - | - | Test-NetConnection |
| `Test-Connection [IPアドレス/ドメイン名]` | 相手に ping(ICMP)を送って、応答を確認する | 既定は4回(`-Count` で回数を指定)<br>`-Quiet` なら、応答があったかを `True` / `False` で返す<br>PowerShell 5.1 は応答時間が `ResponseTime`、7 は `Latency`<br>`ping` でも同様に使える(外部プログラム) | - | - | Test-Connection |

### ソケット

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-NetTCPConnection` | TCP の接続・待ち受けの一覧を表示する | bash の `ss -t` に当たる<br>`State`(`Listen` `Established` など)・`LocalPort`・`RemoteAddress`・`OwningProcess`(PID)が出る | - | - | Get-NetTCPConnection |
| `Get-NetTCPConnection -LocalPort [ポート番号]` | 自端末の指定ポートの状態を調べる | 該当がないと、エラーになる(エラーを隠すなら `-ErrorAction SilentlyContinue`)<br>`ss \| grep [ポート番号]` に当たる | - | - | Get-NetTCPConnection |
| `Get-NetTCPConnection -State Listen` | 自端末の、待ち受け(LISTEN)中の TCP ポートを調べる | `ss -tln` に当たる | - | - | Get-NetTCPConnection |
| `Get-NetTCPConnection -State Listen \| Select-Object -ExpandProperty LocalPort \| Sort-Object -Unique` | LISTEN 中のポート番号の一覧(重複なし・昇順) | UDP は含まれない(`Get-NetUDPEndpoint` で調べる)<br>数値として並べ替わる | - | - | Get-NetTCPConnection, Select-Object, Sort-Object |
| `Get-NetTCPConnection -LocalPort [ポート番号] \| Select-Object LocalPort, State, @{N='Process'; E={(Get-Process -Id $_.OwningProcess).ProcessName}}` | 指定ポートを使っているプロセスの名前を調べる | bash の `ss -p` に当たる<br>`OwningProcess` はプロセスの ID(PID)<br>すでに終了したプロセスは、`Get-Process` でエラーになる | - | - | Get-NetTCPConnection, Select-Object, Get-Process |
| `Get-NetUDPEndpoint` | UDP の待ち受けの一覧を表示する | bash の `ss -u` に当たる<br>UDP には接続の状態がないので、`State` の欄はない | - | - | Get-NetUDPEndpoint |
| `(Get-NetTCPConnection).Count` | TCP の接続・待ち受けの数を数える | bash の `/proc/net/nf_conntrack` の行数に近い(こちらは TCP だけで、UDP は含まれない)<br>数えたいときは、`-State Established` などで絞る | - | - | Get-NetTCPConnection |
| `netstat -ano` | 接続・待ち受けと、プロセスの ID(PID)を表示する | 外部プログラム(`-a` すべて、`-n` 数字のまま、`-o` PID)<br>`netstat -ano \| Select-String [ポート番号]` で、ポートを絞れる<br>`-s` は、プロトコルごとの統計 | - | - | Select-String |

### Wi-Fi

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `netsh wlan show interfaces` | Wi-Fi の接続の状態(SSID・BSSID・信号の強さ・速度・チャンネル)を表示する | 外部プログラム(PowerShell のコマンドレットではない)<br>bash の `iw dev [名前] link` に当たる<br>`Signal` が信号の強さ(%) | - | - | - |
| `netsh wlan show networks mode=bssid` | 周りの Wi-Fi のアクセスポイントを、一覧表示する | bash の `iw dev [名前] scan` に当たる<br>Windows 11 24H2 以降は、位置情報の許可が必要なことがある | - | - | - |
| `netsh wlan show profiles` | 保存されている Wi-Fi の接続設定(プロファイル)を、一覧表示する | 接続した SSID の履歴のようなもの<br>削除は `netsh wlan delete profile name=[名前]` | - | - | - |

### カーネル統計

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `netstat -s` | プロトコル(IPv4・TCP・UDP・ICMP など)ごとの統計を表示する | 外部プログラム<br>再送・エラーなどの回数が、起動してからの累計で出る | - | - | - |
| `netstat -e` | イーサネットの、送受信の統計(バイト数・エラー数)を表示する | 外部プログラム<br>`Get-NetAdapterStatistics` の簡易版 | - | - | - |

### ファイアウォール

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-NetFirewallProfile` | ファイアウォールの、プロファイル(Domain・Private・Public)ごとの有効・無効を表示する | `Enabled` が `True` なら有効<br>どのプロファイルで動いているかは、`Get-NetConnectionProfile` で確認する | - | - | Get-NetFirewallProfile |
| `Get-NetFirewallRule` | ファイアウォール規則の一覧を取得する | PowerShell で実行<br>そのまま実行すると、規則の数が多く、すべての項目が出る | - | - | Get-NetFirewallRule |
| `Get-NetFirewallRule -DisplayName 'iperf3*' \| Get-NetFirewallPortFilter` | 指定した規則の、プロトコル・ポートを表示する | `Get-NetFirewallRule` の出力には、ポートの情報が含まれない<br>`LocalPort` が自端末のポート、`Protocol` が `TCP` / `UDP` | - | - | Get-NetFirewallRule, Get-NetFirewallPortFilter |
| `New-NetFirewallRule` | ファイアウォール規則を新しく作る | 管理者として実行した PowerShell が必要<br>消すときは `Remove-NetFirewallRule` | - | - | New-NetFirewallRule |
| `New-NetFirewallRule -DisplayName 'iperf3 TCP' -Direction Inbound -Protocol TCP -LocalPort 5201 -Action Allow -Profile Any` | iperf3 サーバ(TCP 5201)への受信を許可する規則を作る | 管理者として実行した PowerShell が必要<br>iperf3 の `-u`(UDP)で測るときは、`-Protocol UDP` で別の規則が必要<br>接続できるかは、相手側から `Test-NetConnection` で確認できる | - | - | New-NetFirewallRule |
| `Remove-NetFirewallRule -DisplayName 'iperf3 TCP'` | 表示名が `iperf3 TCP` の規則を削除する | 管理者として実行した PowerShell が必要<br>削除する前に、`Get-NetFirewallRule -DisplayName 'iperf3 TCP'` で、対象を確認する<br>同じ表示名の規則が複数あると、すべて削除される | - | - | Remove-NetFirewallRule, Get-NetFirewallRule |
| `Enable-NetFirewallRule` | 無効になっているファイアウォール規則を、有効にする | 管理者として実行した PowerShell が必要<br>無効にするときは `Disable-NetFirewallRule` | - | - | Enable-NetFirewallRule |
| `Get-NetFirewallRule \| Where-Object { $_.DisplayName -like 'エコー要求' } \| Enable-NetFirewallRule` | 表示名が `エコー要求` の規則を有効にする(ping を受け付けるようにする) | 管理者として実行した PowerShell が必要<br>`-like` はワイルドカードがないと完全一致になる。実際の規則名は `ファイルとプリンターの共有 (エコー要求 - ICMPv4 受信)` のように長いので、`'*エコー要求*'` と書くことが多い<br>規則を新しく作るのではなく、もともとある規則を有効にする | - | - | Enable-NetFirewallRule, Get-NetFirewallRule, Where-Object |

### HTTP

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Invoke-WebRequest [URL]` | URL の内容を取得する(bash の `curl`・`wget`) | `-OutFile [ファイル]` で、ファイルに保存する(`wget` に近い)<br>結果は、本文だけでなく、ステータスコードやヘッダーも持つオブジェクト<br>PowerShell 5.1 では、`-UseBasicParsing` が必要になることがある<br>5.1 では `curl` が、この別名(本物の curl は `curl.exe`) | - | - | Invoke-WebRequest |
| `Invoke-RestMethod [URL]` | Web API を呼び出し、JSON を、オブジェクトにして取得する | JSON は自動で、プロパティを持つオブジェクトになる<br>`-Method Post -Body ...` で、POST などもできる | - | - | Invoke-RestMethod |

## プロセス

### プロセスの確認

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-Process` | プロセスの一覧・詳細を確認する | 別名は `ps` `gps`<br>`CPU` は、起動してからの CPU 時間の合計(秒)で、使用率ではない<br>`WS` は、使っている物理メモリ(単位は 5.1 と 7 で違う) | - | - | Get-Process |
| `Get-Process \| Sort-Object CPU -Descending \| Select-Object -First 10` | CPU時間の多い上位10プロセス | 「いまの使用率」ではなく、累計の CPU 時間(いまの使用率は、`Get-Counter` などで調べる)<br>見出し行は数えないので、`10` | - | - | Get-Process, Select-Object, Sort-Object |
| `Get-Process \| Sort-Object WorkingSet -Descending \| Select-Object -First 10 -Property Name, Id, @{N='MB'; E={[math]::Round($_.WorkingSet / 1MB, 1)}}` | メモリ使用量の多い上位10プロセス(MB) | `WorkingSet` は、使っている物理メモリ(バイト)<br>`MB` の列は、計算プロパティ | - | - | Get-Process, Select-Object, Sort-Object |
| `Get-Process -Name [プロセス名]` | 名前を指定して、プロセスを確認する | `.exe` は付けない<br>ワイルドカードが使える(`Get-Process chrome*`)<br>該当がないと、エラーになる | - | - | Get-Process |
| `Get-Process -Id [PID]` | プロセスの ID(PID)を指定して、プロセスを確認する | PID は、`Get-Process` や `Get-NetTCPConnection` で調べる | - | - | Get-Process |
| `Get-CimInstance Win32_Process \| Select-Object ProcessId, ParentProcessId, Name, CommandLine` | プロセスの PID・親の PID・名前・起動したコマンドを表示する | bash の `ps -eo pid,ppid,cmd` に当たる<br>`Get-Process` では、5.1 だと `CommandLine` が取れない<br>権限のないプロセスは、`CommandLine` が空になる | - | - | Get-CimInstance, Select-Object |
| `Get-Process \| Where-Object { -not $_.Responding }` | 応答のなくなった(固まった)アプリを探す | Windows には、Linux のようなゾンビプロセスはない<br>`Responding` が使えるのは、ウィンドウを持つアプリだけ | - | - | Get-Process, Where-Object |
| `(Get-Process).Count` | プロセスの総数 | - | - | - | Get-Process |
| `(Get-CimInstance Win32_Process \| Measure-Object -Property ThreadCount -Sum).Sum` | スレッドの総数 | bash の `ps -eLf \| wc -l` に当たる<br>`ThreadCount` は、プロセスごとのスレッド数 | - | - | Get-CimInstance, Measure-Object |

### リアルタイム監視

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Start-Process taskmgr` | タスクマネージャーを開く | GUI(ウィンドウ)が開く<br>`Ctrl+Shift+Esc` でも開く<br>`resmon`(リソースモニター)・`perfmon`(パフォーマンスモニター)も、同じ書き方で開ける | - | - | Start-Process |
| `while ($true) { Get-Process \| Sort-Object CPU -Descending \| Select-Object -First 5; Start-Sleep 2; Clear-Host }` | 2秒ごとに、CPU時間の多い上位5プロセスを表示し続ける(bash の `top` に近い) | 止めるときは `Ctrl+C`<br>`Start-Sleep` の数字が、待つ秒数<br>`Clear-Host` で、画面を消してから表示し直す | - | - | Get-Process, Select-Object, Sort-Object, Start-Sleep, Clear-Host |
| `Get-Counter '\Processor(_Total)\% Processor Time' -Continuous` | CPU使用率を、1秒ごとに表示し続ける | 止めるときは `Ctrl+C`<br>日本語版 Windows でカウンタ名が通らないときは、`Get-Counter -ListSet Processor` で名前を確認する | - | - | Get-Counter |

### プロセスの終了・サービス

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Stop-Process` | プロセスを、終了する | 別名は `kill` `spps`<br>強制的に終了する(終了を求めるだけの `SIGTERM` に当たるものはない)<br>PID は `Get-Process` で調べる<br>他のユーザーのプロセスには、管理者として実行した PowerShell が必要 | - | - | Stop-Process |
| `Stop-Process -Name [プロセス名]` | 名前に合うプロセスを、すべて終了する(bash の `pkill`・`killall`) | `.exe` は付けない<br>ワイルドカードが使える(`chrome*` なら、前方一致)<br>先に `Get-Process -Name [プロセス名]` で、対象を確認する | - | - | Stop-Process, Get-Process |
| `(Get-Process [プロセス名]).CloseMainWindow()` | アプリに、ウィンドウを閉じるよう求める(丁寧な終了) | 保存の確認が出ることがある<br>ウィンドウのないプロセスには効かない<br>終了しないときは、`Stop-Process` を使う | - | - | Get-Process |
| `Start-Process` | プログラムを起動する | `-ArgumentList` で引数、`-Wait` で終了まで待つ、`-Verb RunAs` で管理者として実行<br>起動したあと、すぐに次のコマンドに進む(`-Wait` がないとき)<br>`-WindowStyle Hidden` で、ウィンドウを出さない | - | - | Start-Process |
| `Get-Service` | サービスの一覧と状態(実行中・停止)を表示する | bash の `systemctl list-units --type=service` に当たる<br>`Get-Service [名前]` で絞る(ワイルドカードが使える)<br>`Status` が `Running` か `Stopped` | `Get-Service \| Where-Object { $_.Status -eq 'Running' }` | - | Get-Service, Where-Object |
| `Restart-Service` | サービスを、再起動する | 管理者として実行した PowerShell が必要<br>`-Name [サービス名]` か、表示名(`-DisplayName`)で指定する<br>開始は `Start-Service`、停止は `Stop-Service` | - | - | Restart-Service, Start-Service, Stop-Service |
| `Set-Service -Name [サービス名] -StartupType Automatic` | サービスの、起動の種類を変更する | 管理者として実行した PowerShell が必要<br>`Automatic`(自動)・`Manual`(手動)・`Disabled`(無効)<br>bash の `systemctl enable` に近い | - | - | Set-Service |

### ログ

| ターミナル | 説明 | 備考 | 使用例 | タグ | リストボックス |
|---|---|---|---|---|---|
| `Get-WinEvent -LogName System -MaxEvents 20` | システムのイベントログから、新しい順に20件を取得する | bash の `journalctl -n 20` や `dmesg` に近い<br>`-LogName` は `System` `Application` `Security` など(`Security` は管理者が必要)<br>1行のメッセージは `Format-Table -Wrap` などで見る | - | - | Get-WinEvent |
| `Get-WinEvent -FilterHashtable @{LogName='System'; Level=2} -MaxEvents 20` | システムのログから、エラー(レベル 2)だけを取得する | `Level` は 1: 重大、2: エラー、3: 警告、4: 情報<br>`-FilterHashtable` は、`Where-Object` で絞るより高速<br>該当がないと、エラーになる(`-ErrorAction SilentlyContinue` で隠せる) | - | - | Get-WinEvent |
