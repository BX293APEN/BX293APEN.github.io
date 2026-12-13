# 状態の確認

## システム

### 概要

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `arch` | CPUのアーキテクチャ(`x86_64`・`aarch64` など)を表示する | - | - |
| `busybox ls` | BusyBox の `ls` を実行する<br>BusyBox が入っているかの確認にも使える | 組み込み機器・最小構成の環境向け | - |
| `lsusb` | 接続中の USB デバイスを一覧表示する | `usbutils` パッケージが必要 | - |
| `lspci` | PCI デバイス(GPU・NIC など)を一覧表示する | `pciutils` パッケージが必要 | - |

### OS・カーネル

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `lsb_release -a` | OSの確認(ディストリビューション名・バージョン) | 入っていない環境では `cat /etc/os-release` で代用できる | - |
| `uname -r` | カーネルバージョンの確認 | - | - |

## CPU

### CPU情報

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `lscpu` | CPUの構成(モデル名・コア数・キャッシュなど)を表示する | - | 概要 |
| `cat /proc/cpuinfo` | CPUの情報(論理コアごと) | - | - |
| `awk -F: '/model name/ {print $2; exit}' /proc/cpuinfo \| sed 's/^ //'` | CPU名取得(最初のコアの `model name` だけを取り出し、先頭の空白を除く) | `aarch64` などでは `model name` 行がなく、出力が空になることがある | - |

### 周波数

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `awk '{print $1/1000000}' /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq` | コア0のCPU周波数取得 [GHz](ファイルの値は kHz) | - | - |
| `echo "scale=2; $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq) / 1000000" \| bc -l` | コア0のCPU周波数取得 [GHz](小数点以下2桁) | `bc` が必要 | - |
| `awk '{sum+=$1; n++} END {if(n>0) print sum/n/1000000}' /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq` | 全コアのCPU平均周波数 [GHz] | - | - |
| `Get-CimInstance Win32_Processor \| Select-Object -ExpandProperty CurrentClockSpeed` | 現在のCPU周波数 [MHz] | PowerShell で実行 | Windows用 |

### 温度

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `awk '{printf "%.2f\n", $1/1000}' /sys/class/hwmon/hwmon0/temp*_input` | CPUのコア温度一覧取得 [℃](ファイルの値は 1/1000 ℃) | ※ hwmon0にデータがある場合 | - |
| `awk '{printf "%.2f\n", $1/1000}' /sys/class/hwmon/hwmon0/temp1_input` | Core1の温度取得 [℃] | ※ hwmon0にデータがある場合<br>どのセンサかは `temp1_label` で確認する | - |
| `/sys/class/hwmon/hwmon0` | 温度センサの情報が入ったフォルダ | ※ hwmon0にデータがある場合<br>番号は環境で異なる(`cat /sys/class/hwmon/hwmon*/name` で種類を確認) | - |

### 負荷

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `cat /proc/loadavg` | CPU負荷(1・5・15分の平均負荷、実行中/全プロセス数、最後に作られた PID) | - | - |

## メモリ

### メモリ・スワップ

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `free -h` | メモリ使用量の確認 | - | - |
| `swapon --show` | スワップの使用状況 | - | - |

## ストレージ

### ディスク

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `df -h` | ディスク容量の確認 | - | - |
| `lsblk` | ディスク・パーティション構成を一覧表示 | - | 概要 |
| `lsblk -po NAME,SIZE,LABEL,MOUNTPOINT \| head -n1 && lsblk -po NAME,SIZE,LABEL,MOUNTPOINT,UUID,FSTYPE \| grep -E '^(/dev/sd\|/dev/nvme)\|^├─\|^└─'` | 見出し行と、ディスク・パーティションの行だけを表示(UUID・ファイルシステムの種類つき) | `/dev/sd` と `/dev/nvme` だけが対象で、`/dev/mmcblk` などは出ない<br>見出し行には `UUID`・`FSTYPE` が含まれない | - |

## ネットワーク

### インターフェース

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `ip a` | 全インターフェースのアドレス・状態 | - | 概要 |
| `ip link show` | インターフェースの状態確認 | - | - |
| `ip r` | ルーティングテーブル | - | - |
| `ip -s link` | パケット統計(RX/TX の bytes・packets・errors・dropped・carrier・collsns) | - | - |
| `ethtool -S [ethインターフェース名]` | NICの詳細統計 | ドライバが対応している場合のみ | - |
| `cat /proc/net/dev` | 各ネットワークインターフェースの統計 | - | - |
| `cat /proc/net/arp` | ARPテーブル | - | - |
| `/sys/class/net/[インターフェース名]/statistics` | [インターフェース名]の統計情報が入ったフォルダ | - | - |

### ソケット

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `ss -s` | ソケット統計 | - | - |
| `ss -tupn \| grep [ポート番号]` | 自端末の指定ポートの状態を調べる | `-p` のプロセス名は、root でないと他のユーザーのものが出ない | - |
| `ss -tulpn \| grep [ポート番号]` | 自端末の指定ポートが LISTEN しているか調べる | - | - |
| `ss -tulpn \| awk '/LISTEN/ {print $5}' \| awk -F: '{print $NF}' \| sort -nu` | LISTEN 中のポート番号の一覧(重複なし・昇順) | UDP は `LISTEN` ではなく `UNCONN` と表示されるため含まれない | - |
| `cat /proc/net/nf_conntrack` | 追跡中のコネクションの一覧(行数がコネクション数) | `nf_conntrack` モジュールが読み込まれている場合のみ | - |

### Wi-Fi

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `iw dev` | Wi-Fiインターフェース一覧 | - | - |
| `iw dev [Wi-Fiインターフェース名] link` | 接続状態(RSSI、ビットレート) | - | - |
| `iw dev [Wi-Fiインターフェース名] station dump` | 接続中クライアントの詳細(MCS、RSSI、リトライ率) | - | - |
| `iw [Wi-Fiインターフェース名] survey dump` | チャネルの混雑状況(busy time / noise) | - | - |
| `iw reg get` | 電波地域確認 | - | - |
| `cat /proc/net/wireless` | Wi-Fiの品質情報 | - | - |

### カーネル統計

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `tc -s qdisc` | キュー制御(遅延・ドロップ) | - | - |
| `cat /proc/net/softnet_stat` | カーネルのパケット処理統計 | CPUごとに1行、値は16進数 | - |

## プロセス

### ps

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `ps aux` | 全プロセスの一覧 | - | - |
| `ps aux --sort=-%cpu \| head -n 11` | CPU使用率の高い上位10プロセス | 1行目が見出しなので `11` | - |
| `ps aux --sort=-%mem \| head -n 11` | メモリ使用率の高い上位10プロセス | 1行目が見出しなので `11` | - |
| `ps -eo pid,ppid,user,%cpu,%mem,stat,etime,cmd --sort=-%cpu \| head -n 11` | 表示項目を指定して上位10プロセスを表示 | - | - |
| `ps -ef --forest` | プロセスツリー表示 | - | - |
| `ps -p [PID] -o pid,ppid,%cpu,%mem,etime,cmd` | 指定PIDの詳細 | - | - |
| `ps -eo stat,pid,ppid,cmd \| awk '$1 ~ /^Z/'` | ゾンビプロセスの検索 | - | - |
| `ps -eLf \| wc -l` | スレッド総数 | 見出し行を含むので、実際は1少ない | - |

### top

| ターミナル | 説明 | 備考 | タグ |
|---|---|---|---|
| `top` | リアルタイムでプロセス・リソースを監視 | `q` で終了 | - |
| `top -d [秒]` | [秒]間隔でプロセス・リソースを監視 | - | - |
| `top -d 1` | 更新間隔を1秒に変更 | 上の `-d [秒]` の例 | - |
| `top -b -n 1` | バッチモード(非対話)で1回だけ出力 | - | - |
| `top -o [フィールド]` | [フィールド]でソートして起動 | - | - |
| `top -o %MEM` | メモリ使用率順でソートして起動 | 上の `-o [フィールド]` の例 | - |
| `top -u [ユーザー名]` | 指定ユーザーのプロセスのみ表示 | - | - |
| `top -p [PID]` | 指定PIDのみ監視 | - | - |
| `top -H -p [PID]` | 指定PIDのスレッド単位で表示 | - | - |
| `top -b -n 1 \| head -n 3 \| tail -n 1` | `%Cpu` の行だけを取り出す | - | 負荷 |
