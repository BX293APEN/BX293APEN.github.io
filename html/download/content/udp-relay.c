/**
 * # udp-relay.c
 *
 * **概要**: UDP を *2バイト長さ付きフレーム* に包んで TCP に載せる中継。
 * socat と違い、**データグラムの境界を保つ** (Moonlight / Sunshine 用)。
 * `udp-relay.py` の C 言語版で、単一スレッド + `poll()` のイベントループで動く。
 *
 * ## 構成
 *
 * ```text
 * Moonlight --UDP--> [client] --TCP(framed)--> SSH -L --> [host] --UDP--> Sunshine
 * ```
 *
 * ## コマンドライン
 *
 * | 引数 | 必須 | 既定値 | 意味 |
 * | --- | --- | --- | --- |
 * | `mode` | ○ | - | `host` (Sunshine 側) または `client` (Moonlight 側) |
 * | `--offset` | - | `10000` | 中継用 TCP ポート = UDP ポート + offset (両側で一致させる) |
 * | `--ports` | - | `47998,47999,48000,48002` | 中継する UDP ポート (カンマ区切り) |
 *
 * ## 再接続
 *
 * | 仕組み | 内容 |
 * | --- | --- |
 * | `SIO_UDP_CONNRESET` 無効化 (Windows) | 相手の UDP ソケットが閉じても受信を止めない |
 * | `ECONNRESET` / `ECONNREFUSED` の無視 | ICMP エラーで受信ループを止めない |
 * | アイドルタイムアウト | `IDLE_TIMEOUT` 秒通信が無いセッションを破棄し、次の接続を新規にする |
 *
 * ## フレーム形式
 *
 * | オフセット | サイズ | 内容 |
 * | --- | --- | --- |
 * | 0 | 2 byte | ペイロード長 (ビッグエンディアン) |
 * | 2 | N byte | UDP ペイロード |
 *
 * ## ビルド
 *
 * | 環境 | コマンド |
 * | --- | --- |
 * | Linux / macOS | `cc -O2 -Wall -o udp-relay udp-relay.c` |
 * | MinGW (Windows) | `gcc -O2 -Wall -o udp-relay.exe udp-relay.c -lws2_32` |
 * | MSVC (Windows) | `cl /O2 udp-relay.c ws2_32.lib` |
 *
 * ## Python 版との違い
 *
 * | 項目 | Python 版 | C 版 |
 * | --- | --- | --- |
 * | イベントループ | `asyncio` | `poll()` / `WSAPoll()` |
 * | TCP 接続 (client) | 非同期 `open_connection` | ブロッキング `connect()` (相手はループバックなので即時) |
 * | 接続前のキュー | `asyncio.Queue` (`QUEUE_SIZE`) | 不要 (接続完了後に送信) |
 * | 送信バッファ上限 | `get_write_buffer_size()` | フレームキュー (バイト数・個数・滞留時間) |
 */

#ifndef _WIN32
#define _GNU_SOURCE
#endif

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifdef _WIN32
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0600 /* WSAPoll() に Vista 以降が必要 */
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#else
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <signal.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <unistd.h>
#endif

/**
 * ## プラットフォーム差を吸収するマクロ・型
 *
 * | 名前 | Windows | POSIX | 意味 |
 * | --- | --- | --- | --- |
 * | `sock_t` | `SOCKET` | `int` | ソケット記述子の型 |
 * | `INVALID_SOCK` | `INVALID_SOCKET` | `-1` | 無効なソケット |
 * | `sock_close(s)` | `closesocket(s)` | `close(s)` | ソケットを閉じる |
 * | `sock_poll(f,n,ms)` | `WSAPoll(f,n,ms)` | `poll(f,n,ms)` | イベント待ち |
 * | `sock_errno()` | `WSAGetLastError()` | `errno` | 直近のソケットエラー |
 * | `E_WOULDBLOCK` | `WSAEWOULDBLOCK` | `EWOULDBLOCK` | 非ブロッキングで待ちが必要 |
 * | `E_INTR` | `WSAEINTR` | `EINTR` | シグナルによる中断 |
 * | `E_CONNRESET` | `WSAECONNRESET` | `ECONNRESET` | ICMP 到達不能の通知 (UDP) |
 * | `E_CONNREFUSED` | `WSAECONNREFUSED` | `ECONNREFUSED` | ICMP ポート到達不能 (UDP) |
 */
#ifdef _WIN32
typedef SOCKET sock_t;
#define INVALID_SOCK INVALID_SOCKET
#define sock_close(s) closesocket(s)
#define sock_poll(f, n, ms) WSAPoll((f), (ULONG)(n), (ms))
#define sock_errno() WSAGetLastError()
#define E_WOULDBLOCK WSAEWOULDBLOCK
#define E_INTR WSAEINTR
#define E_CONNRESET WSAECONNRESET
#define E_CONNREFUSED WSAECONNREFUSED
#ifndef SIO_UDP_CONNRESET
#define SIO_UDP_CONNRESET _WSAIOW(IOC_VENDOR, 12)
#endif
#else
typedef int sock_t;
#define INVALID_SOCK (-1)
#define sock_close(s) close(s)
#define sock_poll(f, n, ms) poll((f), (nfds_t)(n), (ms))
#define sock_errno() errno
#define E_WOULDBLOCK EWOULDBLOCK
#define E_INTR EINTR
#define E_CONNRESET ECONNRESET
#define E_CONNREFUSED ECONNREFUSED
#endif

/**
 * ## 定数
 *
 * | 名前 | 値 | 意味 |
 * | --- | --- | --- |
 * | `MAX_WRITE_BUFFER` | `256 * 1024` | **送信キューのバイト数上限**: 超える場合は古いフレームから破棄する |
 * | `QUEUE_LEN` | `1024` | 送信キューに入るフレーム数の上限 |
 * | `MAX_QUEUE_AGE` | `0.05` | 未送信フレームの寿命 (秒) |
 * | `TCP_SNDBUF` | `64 * 1024` | TCP 送信バッファの要求サイズ (破棄できない滞留を減らす) |
 * | `UDP_RCVBUF` | `4 * 1024 * 1024` | UDP 受信バッファの要求サイズ (バースト対策) |
 * | `IDLE_TIMEOUT` | `30.0` | **アイドルタイムアウト (秒)**: どちらの向きにも通信が無い client セッションを片付ける (Moonlight 終了後に残った古いセッションが再接続を邪魔しないようにする) |
 * | `MAX_PAYLOAD` | `65535` | 1フレームのペイロード最大長 (2バイト長の上限) |
 * | `IN_CAP` | `2 * (2 + MAX_PAYLOAD)` | TCP 受信バッファ容量 (未完フレームが残っても必ず空きが出る大きさ) |
 * | `MAX_PORTS` | `32` | `--ports` で指定できる最大数 |
 * | `MAX_LISTENERS` | `MAX_PORTS * 2` | 待ち受けソケットの最大数 (client は IPv4 / IPv6 の2系統) |
 * | `POLL_MS` | `500` | `poll()` のタイムアウト (ミリ秒)。アイドル確認の周期 |
 * | `DRAIN_LIMIT` | `64` | 1回のイベントで連続処理する最大データグラム数 |
 */
#define MAX_WRITE_BUFFER (256 * 1024)
#define QUEUE_LEN 1024
#define MAX_QUEUE_AGE 0.05
#define TCP_SNDBUF (64 * 1024)
#define UDP_RCVBUF (4 * 1024 * 1024)
#define IDLE_TIMEOUT 30.0
#define MAX_PAYLOAD 65535
#define IN_CAP (2 * (2 + MAX_PAYLOAD))
#define MAX_PORTS 32
#define MAX_LISTENERS (MAX_PORTS * 2)
#define POLL_MS 500
#define DRAIN_LIMIT 64

/**
 * ## `Role` (enum)
 *
 * | メンバ | 意味 |
 * | --- | --- |
 * | `ROLE_HOST` | Sunshine 側。TCP を受けて UDP に変換する |
 * | `ROLE_CLIENT` | Moonlight 側。UDP を受けて TCP に変換する |
 */
typedef enum { ROLE_HOST, ROLE_CLIENT } Role;

/**
 * ## `Listener` (struct)
 *
 * 待ち受けソケット1つ分。
 *
 * | メンバ | 型 | 意味 |
 * | --- | --- | --- |
 * | `fd` | `sock_t` | host: TCP の listen ソケット / client: UDP の bind ソケット |
 * | `udp_port` | `int` | 中継対象の UDP ポート |
 * | `tcp_port` | `int` | 中継用 TCP ポート (`udp_port + offset`) |
 */
typedef struct {
    sock_t fd;
    int udp_port;
    int tcp_port;
} Listener;

/**
 * ## `UDPPacket` (struct)
 *
 * 送信待ちの1フレーム。
 *
 * | メンバ | 型 | 意味 |
 * | --- | --- | --- |
 * | `size` | `size_t` | `data` の長さ (サイズタグ 2 byte を含む) |
 * | `queued` | `double` | キューに積んだ時刻 (秒) |
 * | `data` | `uint8_t[]` | サイズタグ + UDP データ (可変長) |
 */
typedef struct {
    size_t size;
    double queued;
    uint8_t data[];
} UDPPacket;

/**
 * ## `Session` (struct)
 *
 * 中継セッション1本分 (TCP 接続1本に対応)。
 *
 * | メンバ | 型 | 意味 |
 * | --- | --- | --- |
 * | `next` | `Session *` | 単方向リストの次要素 |
 * | `lst` | `Listener *` | このセッションを作った待ち受け |
 * | `tcp` | `sock_t` | 中継用 TCP ソケット |
 * | `udp` | `sock_t` | host のみ: Sunshine へ向かう接続済み UDP ソケット (client は `INVALID_SOCK`) |
 * | `peer` | `struct sockaddr_storage` | client のみ: Moonlight 側の送信元アドレス |
 * | `peer_len` | `socklen_t` | `peer` の有効長 |
 * | `in` | `uint8_t[IN_CAP]` | TCP 受信バッファ (未完フレームを含む) |
 * | `in_len` | `size_t` | `in` の有効バイト数 |
 * | `q` | `UDPPacket *[QUEUE_LEN]` | 送信キュー (リングバッファ) |
 * | `q_head` | `size_t` | 最古フレームの位置 |
 * | `q_count` | `size_t` | キュー内のフレーム数 |
 * | `q_bytes` | `size_t` | キュー内の `size` の合計 |
 * | `sent` | `size_t` | 最古フレームの送信済みバイト数 |
 * | `last` | `double` | 最後に通信があった時刻 (秒) |
 * | `dead` | `int` | 非 0 なら破棄予定 |
 */
typedef struct Session {
    struct Session *next;
    Listener *lst;
    sock_t tcp;
    sock_t udp;
    struct sockaddr_storage peer;
    socklen_t peer_len;
    uint8_t in[IN_CAP];
    size_t in_len;
    UDPPacket *q[QUEUE_LEN];
    size_t q_head;
    size_t q_count;
    size_t q_bytes;
    size_t sent;
    double last;
    int dead;
} Session;

/**
 * ## `PollKind` (enum)
 *
 * `poll()` に登録した各 fd が何かを示す。
 *
 * | メンバ | 意味 |
 * | --- | --- |
 * | `PK_LISTENER` | 待ち受けソケット (host: accept / client: UDP 受信) |
 * | `PK_TCP` | セッションの TCP ソケット |
 * | `PK_UDP` | host セッションの UDP ソケット |
 */
typedef enum { PK_LISTENER, PK_TCP, PK_UDP } PollKind;

/**
 * ## `PollTag` (struct)
 *
 * `pollfd` 配列の各要素と1対1で対応する、持ち主の情報。
 *
 * | メンバ | 型 | 意味 |
 * | --- | --- | --- |
 * | `kind` | `PollKind` | fd の種類 |
 * | `lst` | `Listener *` | `PK_LISTENER` のときの待ち受け |
 * | `s` | `Session *` | `PK_TCP` / `PK_UDP` のときのセッション |
 */
typedef struct {
    PollKind kind;
    Listener *lst;
    Session *s;
} PollTag;

/**
 * ## グローバル状態
 *
 * | 名前 | 型 | 意味 |
 * | --- | --- | --- |
 * | `g_role` | `Role` | 起動モード |
 * | `g_listeners` | `Listener[]` | 待ち受け一覧 |
 * | `g_nlisteners` | `int` | `g_listeners` の使用数 |
 * | `g_sessions` | `Session *` | セッションリストの先頭 |
 */
static Role g_role;
static Listener g_listeners[MAX_LISTENERS];
static int g_nlisteners;
static Session *g_sessions;

/**
 * ## `die`
 *
 * メッセージを表示して異常終了する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `msg` | `const char *` | 表示するメッセージ |
 *
 * **戻り値**: なし (戻らない)
 */
static void die(const char *msg)
{
    fprintf(stderr, "%s\n", msg);
    exit(1);
}

/**
 * ## `errmsg`
 *
 * ソケットエラー番号を、表示用の文字列にする。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `e` | `int` | `sock_errno()` の値 |
 *
 * | 戻り値 | 意味 |
 * | --- | --- |
 * | POSIX | `strerror(e)` の文字列 |
 * | Windows | `"Winsock error"` (番号は呼び出し側で併記する) |
 */
static const char *errmsg(int e)
{
#ifdef _WIN32
    (void)e;
    return "Winsock error";
#else
    return strerror(e);
#endif
}

/**
 * ## `now_sec`
 *
 * 単調増加する現在時刻を返す。
 *
 * **戻り値**: 秒 (`double`)
 */
static double now_sec(void)
{
#ifdef _WIN32
    return (double)GetTickCount64() / 1000.0;
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1e9;
#endif
}

/**
 * ## `net_init`
 *
 * ソケット層を初期化する (Windows: `WSAStartup`、POSIX: `SIGPIPE` 無視)。
 *
 * **戻り値**: なし
 */
static void net_init(void)
{
#ifdef _WIN32
    WSADATA w;
    if (WSAStartup(MAKEWORD(2, 2), &w) != 0) die("WSAStartup に失敗");
#else
    signal(SIGPIPE, SIG_IGN);
#endif
}

/**
 * ## `set_nonblock`
 *
 * ソケットを非ブロッキングにする。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `sock_t` | 対象ソケット |
 *
 * **戻り値**: なし
 */
static void set_nonblock(sock_t s)
{
#ifdef _WIN32
    u_long on = 1;
    ioctlsocket(s, FIONBIO, &on);
#else
    fcntl(s, F_SETFL, fcntl(s, F_GETFL, 0) | O_NONBLOCK);
#endif
}

/**
 * ## `set_nodelay`
 *
 * `TCP_NODELAY` を有効にして遅延を減らす。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `sock_t` | TCP ソケット |
 *
 * **戻り値**: なし
 */
static void set_nodelay(sock_t s)
{
    int on = 1;
    setsockopt(s, IPPROTO_TCP, TCP_NODELAY, (const char *)&on, sizeof on);
}

/**
 * ## `udp_ignore_connreset`
 *
 * **Windows の注意**: 相手が UDP ソケットを閉じたときの ICMP エラー
 * (`WSAECONNRESET`) で受信が止まるのを防ぐ。POSIX では何もしない。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `sock_t` | UDP ソケット |
 *
 * **戻り値**: なし
 */
static void udp_ignore_connreset(sock_t s)
{
#ifdef _WIN32
    DWORD off = FALSE, ret = 0;
    WSAIoctl(s, SIO_UDP_CONNRESET, &off, sizeof off, NULL, 0, &ret, NULL, NULL);
#else
    (void)s;
#endif
}

/**
 * ## `set_bufsize`
 *
 * ソケットのカーネルバッファサイズを要求する (OS が調整・制限する場合がある)。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `sock_t` | 対象ソケット |
 * | `opt` | `int` | `SO_SNDBUF` または `SO_RCVBUF` |
 * | `size` | `int` | 要求サイズ (byte) |
 *
 * **戻り値**: なし
 */
static void set_bufsize(sock_t s, int opt, int size)
{
    setsockopt(s, SOL_SOCKET, opt, (const char *)&size, sizeof size);
}

/**
 * ## `addr_equal`
 *
 * 2つのソケットアドレス (アドレス + ポート) が同じか比較する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `a` | `const struct sockaddr_storage *` | 比較対象 |
 * | `b` | `const struct sockaddr_storage *` | 比較対象 |
 *
 * | 戻り値 | 意味 |
 * | --- | --- |
 * | `1` | 同じ |
 * | `0` | 異なる |
 */
static int addr_equal(const struct sockaddr_storage *a, const struct sockaddr_storage *b)
{
    if (a->ss_family != b->ss_family) return 0;
    if (a->ss_family == AF_INET) {
        const struct sockaddr_in *x = (const struct sockaddr_in *)a;
        const struct sockaddr_in *y = (const struct sockaddr_in *)b;
        return x->sin_port == y->sin_port && x->sin_addr.s_addr == y->sin_addr.s_addr;
    }
    if (a->ss_family == AF_INET6) {
        const struct sockaddr_in6 *x = (const struct sockaddr_in6 *)a;
        const struct sockaddr_in6 *y = (const struct sockaddr_in6 *)b;
        return x->sin6_port == y->sin6_port &&
               memcmp(&x->sin6_addr, &y->sin6_addr, sizeof x->sin6_addr) == 0;
    }
    return 0;
}

/**
 * ## `session_new`
 *
 * セッションを確保してリストの先頭に追加する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `lst` | `Listener *` | 元になった待ち受け |
 * | `tcp` | `sock_t` | 中継用 TCP ソケット (所有権を渡す) |
 *
 * | 戻り値 | 意味 |
 * | --- | --- |
 * | 非 `NULL` | 作成したセッション |
 * | `NULL` | メモリ不足 (`tcp` は閉じられる) |
 */
static Session *session_new(Listener *lst, sock_t tcp)
{
    Session *s = (Session *)calloc(1, sizeof *s);
    if (!s) {
        sock_close(tcp);
        return NULL;
    }
    s->lst = lst;
    s->tcp = tcp;
    s->udp = INVALID_SOCK;
    s->last = now_sec();
    set_nodelay(tcp);
    set_bufsize(tcp, SO_SNDBUF, TCP_SNDBUF);
    set_nonblock(tcp);
    s->next = g_sessions;
    g_sessions = s;
    return s;
}

/**
 * ## `session_reap`
 *
 * `dead` が立ったセッションをすべて閉じて解放する。
 *
 * **戻り値**: なし
 */
static void session_reap(void)
{
    Session **pp = &g_sessions;
    while (*pp) {
        Session *s = *pp;
        if (!s->dead) {
            pp = &s->next;
            continue;
        }
        *pp = s->next;
        sock_close(s->tcp);
        if (s->udp != INVALID_SOCK) sock_close(s->udp);
        while (s->q_count > 0) {
            free(s->q[s->q_head]);
            s->q_head = (s->q_head + 1) % QUEUE_LEN;
            s->q_count--;
        }
        free(s);
    }
}

/**
 * ## `drop_oldest`
 *
 * **未送信**の最古フレームを1つ、丸ごと破棄する。
 * 先頭が送信途中の場合は、TCP の区切りを保つために残し、2番目を破棄する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `Session *` | 対象セッション |
 *
 * | 戻り値 | 意味 |
 * | --- | --- |
 * | `1` | 破棄した |
 * | `0` | 破棄できるフレームが無い |
 */
static int drop_oldest(Session *s)
{
    size_t skip = s->sent > 0 ? 1 : 0;
    size_t i;

    if (s->q_count <= skip) return 0;
    i = (s->q_head + skip) % QUEUE_LEN;
    s->q_bytes -= s->q[i]->size;
    free(s->q[i]);
    if (skip) s->q[i] = s->q[s->q_head]; /* 送信途中のフレームを1つ後ろへ詰める */
    s->q_head = (s->q_head + 1) % QUEUE_LEN;
    s->q_count--;
    return 1;
}

/**
 * ## `flush_out`
 *
 * キューの古い順に TCP へ書けるだけ書く。
 * 送信を始める前に寿命切れになったフレームは破棄する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `Session *` | 対象セッション (切断を検知すると `dead` を立てる) |
 *
 * **戻り値**: なし
 */
static void flush_out(Session *s)
{
    while (s->q_count > 0) {
        UDPPacket *p = s->q[s->q_head];
        int n;

        if (s->sent == 0 && now_sec() - p->queued > MAX_QUEUE_AGE) {
            drop_oldest(s);
            continue;
        }
        n = (int)send(s->tcp, (const char *)p->data + s->sent, (int)(p->size - s->sent), 0);
        if (n < 0) {
            int e = sock_errno();
            if (e == E_INTR) continue;
            if (e != E_WOULDBLOCK) s->dead = 1;
            return;
        }
        s->sent += (size_t)n;
        if (s->sent == p->size) {
            s->q_bytes -= p->size;
            free(p);
            s->q_head = (s->q_head + 1) % QUEUE_LEN;
            s->q_count--;
            s->sent = 0;
        }
    }
}

/**
 * ## `send_frame`
 *
 * フレーム (2バイト長 + ペイロード) をキューに積んで送る。
 * 上限を超える場合は、新しいフレームが入るまで**古いフレームを破棄**する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `Session *` | 送信先セッション |
 * | `data` | `const uint8_t *` | UDP ペイロード |
 * | `len` | `size_t` | ペイロード長 (`MAX_PAYLOAD` 以下) |
 *
 * **戻り値**: なし
 */
static void send_frame(Session *s, const uint8_t *data, size_t len)
{
    UDPPacket *p;

    if (s->dead || len > MAX_PAYLOAD) return;
    p = (UDPPacket *)malloc(sizeof *p + 2 + len);
    if (!p) return;
    p->size = 2 + len;
    p->queued = now_sec();
    p->data[0] = (uint8_t)(len >> 8);
    p->data[1] = (uint8_t)(len & 0xff);
    memcpy(p->data + 2, data, len);

    while (s->q_count == QUEUE_LEN || s->q_bytes + p->size > MAX_WRITE_BUFFER) {
        if (!drop_oldest(s)) break;
    }
    s->q[(s->q_head + s->q_count) % QUEUE_LEN] = p;
    s->q_count++;
    s->q_bytes += p->size;
    flush_out(s);
}

/**
 * ## `deliver`
 *
 * TCP から取り出した1フレームを UDP として送り出す。
 *
 * | 役割 | 送信方法 |
 * | --- | --- |
 * | `ROLE_HOST` | 接続済み UDP ソケットで `send()` (宛先は Sunshine) |
 * | `ROLE_CLIENT` | 待ち受けソケットから `sendto()` (宛先は Moonlight) |
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `Session *` | 対象セッション |
 * | `data` | `const uint8_t *` | UDP ペイロード |
 * | `len` | `size_t` | ペイロード長 |
 *
 * **戻り値**: なし (送信エラーは UDP らしく無視)
 */
static void deliver(Session *s, const uint8_t *data, size_t len)
{
    if (g_role == ROLE_HOST) {
        send(s->udp, (const char *)data, (int)len, 0);
    } else {
        sendto(s->lst->fd, (const char *)data, (int)len, 0,
               (const struct sockaddr *)&s->peer, s->peer_len);
    }
    s->last = now_sec();
}

/**
 * ## `on_tcp_readable`
 *
 * TCP からデータを読み、完成したフレームを順に `deliver()` する。
 * 切断・エラー時はセッションを `dead` にする。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `Session *` | 対象セッション |
 *
 * **戻り値**: なし
 */
static void on_tcp_readable(Session *s)
{
    size_t off = 0;
    int n = (int)recv(s->tcp, (char *)s->in + s->in_len, (int)(IN_CAP - s->in_len), 0);

    if (n == 0) {
        s->dead = 1;
        return;
    }
    if (n < 0) {
        int e = sock_errno();
        if (e != E_WOULDBLOCK && e != E_INTR) s->dead = 1;
        return;
    }
    s->in_len += (size_t)n;

    while (s->in_len - off >= 2) {
        size_t len = ((size_t)s->in[off] << 8) | s->in[off + 1];
        if (s->in_len - off < 2 + len) break;
        deliver(s, s->in + off + 2, len);
        off += 2 + len;
    }
    if (off > 0) {
        memmove(s->in, s->in + off, s->in_len - off);
        s->in_len -= off;
    }
}

/**
 * ## `on_host_udp_readable`
 *
 * host: Sunshine からの UDP 応答を読み、TCP フレームにして返す。
 * ICMP 由来のエラー (`ECONNREFUSED` など) は無視する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `s` | `Session *` | 対象セッション |
 *
 * **戻り値**: なし
 */
static void on_host_udp_readable(Session *s)
{
    static uint8_t buf[MAX_PAYLOAD + 1];
    int i;
    for (i = 0; i < DRAIN_LIMIT; i++) {
        int n = (int)recv(s->udp, (char *)buf, sizeof buf, 0);
        if (n < 0) {
            int e = sock_errno();
            if (e == E_CONNRESET || e == E_CONNREFUSED || e == E_INTR) continue;
            break; /* E_WOULDBLOCK など */
        }
        send_frame(s, buf, (size_t)n);
        s->last = now_sec();
    }
}

/**
 * ## `on_host_accept`
 *
 * host: TCP 接続を受け付け、接続1本につき UDP ソケット1つを割り当てる。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `l` | `Listener *` | TCP の待ち受け |
 *
 * **戻り値**: なし
 */
static void on_host_accept(Listener *l)
{
    sock_t tcp = accept(l->fd, NULL, NULL);
    sock_t udp;
    struct sockaddr_in to;
    Session *s;

    if (tcp == INVALID_SOCK) return;
    udp = socket(AF_INET, SOCK_DGRAM, 0);
    memset(&to, 0, sizeof to);
    to.sin_family = AF_INET;
    to.sin_port = htons((unsigned short)l->udp_port);
    to.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (udp == INVALID_SOCK || connect(udp, (struct sockaddr *)&to, sizeof to) != 0) {
        fprintf(stderr, "host: UDP %d への接続に失敗 (%s / %d)\n", l->udp_port, errmsg(sock_errno()), sock_errno());
        if (udp != INVALID_SOCK) sock_close(udp);
        sock_close(tcp);
        return;
    }
    udp_ignore_connreset(udp);
    set_bufsize(udp, SO_RCVBUF, UDP_RCVBUF);
    set_nonblock(udp);
    s = session_new(l, tcp);
    if (!s) {
        sock_close(udp);
        return;
    }
    s->udp = udp;
}

/**
 * ## `connect_tcp_local`
 *
 * client: `127.0.0.1` の中継用 TCP ポートへ接続する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `port` | `int` | 接続先 TCP ポート |
 *
 * | 戻り値 | 意味 |
 * | --- | --- |
 * | 有効なソケット | 接続成功 |
 * | `INVALID_SOCK` | 失敗 (メッセージを表示済み) |
 */
static sock_t connect_tcp_local(int port)
{
    struct sockaddr_in to;
    sock_t t = socket(AF_INET, SOCK_STREAM, 0);

    if (t == INVALID_SOCK) return INVALID_SOCK;
    memset(&to, 0, sizeof to);
    to.sin_family = AF_INET;
    to.sin_port = htons((unsigned short)port);
    to.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (connect(t, (struct sockaddr *)&to, sizeof to) != 0) {
        fprintf(stderr, "client: TCP %d 接続失敗: %s (%d)\n", port, errmsg(sock_errno()), sock_errno());
        sock_close(t);
        return INVALID_SOCK;
    }
    return t;
}

/**
 * ## `on_client_udp_readable`
 *
 * client: Moonlight からの UDP を受け、**送信元ごとに** TCP 接続を張って中継する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `l` | `Listener *` | UDP の待ち受け |
 *
 * **戻り値**: なし
 */
static void on_client_udp_readable(Listener *l)
{
    static uint8_t buf[MAX_PAYLOAD + 1];
    int i;
    for (i = 0; i < DRAIN_LIMIT; i++) {
        struct sockaddr_storage from;
        socklen_t flen = sizeof from;
        Session *s;
        int n = (int)recvfrom(l->fd, (char *)buf, sizeof buf, 0, (struct sockaddr *)&from, &flen);

        if (n < 0) {
            int e = sock_errno();
            if (e == E_CONNRESET || e == E_CONNREFUSED || e == E_INTR) continue;
            break;
        }
        for (s = g_sessions; s; s = s->next) {
            if (!s->dead && s->lst == l && addr_equal(&s->peer, &from)) break;
        }
        if (!s) {
            sock_t t = connect_tcp_local(l->tcp_port);
            if (t == INVALID_SOCK) continue; /* パケットは破棄 */
            s = session_new(l, t);
            if (!s) continue;
            s->peer = from;
            s->peer_len = flen;
        }
        send_frame(s, buf, (size_t)n);
        s->last = now_sec();
    }
}

/**
 * ## `add_host_listener`
 *
 * host: `127.0.0.1:(port+offset)` で TCP を待ち受ける。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `port` | `int` | 中継対象の UDP ポート |
 * | `offset` | `int` | TCP ポートへのオフセット |
 *
 * **戻り値**: なし (失敗時は `die()`)
 */
static void add_host_listener(int port, int offset)
{
    Listener *l = &g_listeners[g_nlisteners];
    struct sockaddr_in a;
    sock_t s = socket(AF_INET, SOCK_STREAM, 0);

    if (s == INVALID_SOCK) die("socket() に失敗");
#ifndef _WIN32
    {
        int on = 1;
        setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &on, sizeof on);
    }
#endif
    memset(&a, 0, sizeof a);
    a.sin_family = AF_INET;
    a.sin_port = htons((unsigned short)(port + offset));
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(s, (struct sockaddr *)&a, sizeof a) != 0 || listen(s, SOMAXCONN) != 0) {
        fprintf(stderr, "host: TCP 127.0.0.1:%d の待ち受けに失敗: %s (%d)\n", port + offset, errmsg(sock_errno()), sock_errno());
        exit(1);
    }
    set_nonblock(s);
    l->fd = s;
    l->udp_port = port;
    l->tcp_port = port + offset;
    g_nlisteners++;
    printf("host: TCP 127.0.0.1:%d -> UDP 127.0.0.1:%d\n", port + offset, port);
    fflush(stdout);
}

/**
 * ## `add_client_listener`
 *
 * client: 指定アドレスの UDP ポートを待ち受ける。
 * **IPv4 / IPv6 両方**を張るのは、`localhost` が `::1` に解決される環境に対応するため。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `port` | `int` | 待ち受ける UDP ポート |
 * | `offset` | `int` | TCP ポートへのオフセット |
 * | `v6` | `int` | `0`: `127.0.0.1` / 非 0: `::1` |
 *
 * | 戻り値 | 意味 |
 * | --- | --- |
 * | `1` | 待ち受け成功 |
 * | `0` | 失敗 (メッセージを表示済み) |
 */
static int add_client_listener(int port, int offset, int v6)
{
    Listener *l = &g_listeners[g_nlisteners];
    const char *name = v6 ? "::1" : "127.0.0.1";
    sock_t s = socket(v6 ? AF_INET6 : AF_INET, SOCK_DGRAM, 0);
    int rc;

    if (s == INVALID_SOCK) {
        fprintf(stderr, "client: UDP %s:%d 待ち受け失敗: %s (%d)\n", name, port, errmsg(sock_errno()), sock_errno());
        return 0;
    }
    if (v6) {
        struct sockaddr_in6 a;
        int on = 1;
        setsockopt(s, IPPROTO_IPV6, IPV6_V6ONLY, (const char *)&on, sizeof on);
        memset(&a, 0, sizeof a);
        a.sin6_family = AF_INET6;
        a.sin6_port = htons((unsigned short)port);
        a.sin6_addr = in6addr_loopback;
        rc = bind(s, (struct sockaddr *)&a, sizeof a);
    } else {
        struct sockaddr_in a;
        memset(&a, 0, sizeof a);
        a.sin_family = AF_INET;
        a.sin_port = htons((unsigned short)port);
        a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        rc = bind(s, (struct sockaddr *)&a, sizeof a);
    }
    if (rc != 0) {
        fprintf(stderr, "client: UDP %s:%d 待ち受け失敗: %s (%d)\n", name, port, errmsg(sock_errno()), sock_errno());
        sock_close(s);
        return 0;
    }
    udp_ignore_connreset(s);
    set_bufsize(s, SO_RCVBUF, UDP_RCVBUF);
    set_nonblock(s);
    l->fd = s;
    l->udp_port = port;
    l->tcp_port = port + offset;
    g_nlisteners++;
    printf("client: UDP %s:%d -> TCP 127.0.0.1:%d\n", name, port, port + offset);
    fflush(stdout);
    return 1;
}

/**
 * ## `event_loop`
 *
 * `poll()` で全 fd を監視し、イベントを処理する。戻らない。
 * 毎周回で、client のアイドルセッション破棄と `dead` セッションの回収も行う。
 *
 * **戻り値**: なし
 */
static void event_loop(void)
{
    struct pollfd *pf = NULL;
    PollTag *tags = NULL;
    size_t cap = 0;

    for (;;) {
        size_t n = 0, need = (size_t)g_nlisteners, i;
        Session *s;
        int r;

        for (s = g_sessions; s; s = s->next) need += 2;
        if (need > cap) {
            cap = need * 2;
            pf = (struct pollfd *)realloc(pf, cap * sizeof *pf);
            tags = (PollTag *)realloc(tags, cap * sizeof *tags);
            if (!pf || !tags) die("メモリ不足");
        }

        for (i = 0; i < (size_t)g_nlisteners; i++, n++) {
            pf[n].fd = g_listeners[i].fd;
            pf[n].events = POLLIN;
            pf[n].revents = 0;
            tags[n].kind = PK_LISTENER;
            tags[n].lst = &g_listeners[i];
            tags[n].s = NULL;
        }
        for (s = g_sessions; s; s = s->next) {
            pf[n].fd = s->tcp;
            pf[n].events = POLLIN | (s->q_count > 0 ? POLLOUT : 0);
            pf[n].revents = 0;
            tags[n].kind = PK_TCP;
            tags[n].lst = NULL;
            tags[n].s = s;
            n++;
            if (s->udp != INVALID_SOCK) {
                pf[n].fd = s->udp;
                pf[n].events = POLLIN;
                pf[n].revents = 0;
                tags[n].kind = PK_UDP;
                tags[n].lst = NULL;
                tags[n].s = s;
                n++;
            }
        }

        r = sock_poll(pf, n, POLL_MS);
        if (r < 0) {
            if (sock_errno() == E_INTR) continue;
            die("poll() に失敗");
        }

        for (i = 0; i < n && r > 0; i++) {
            short ev = pf[i].revents;
            if (!ev) continue;
            switch (tags[i].kind) {
            case PK_LISTENER:
                if (g_role == ROLE_HOST) on_host_accept(tags[i].lst);
                else on_client_udp_readable(tags[i].lst);
                break;
            case PK_TCP:
                if (tags[i].s->dead) break;
                if (ev & (POLLIN | POLLHUP | POLLERR)) on_tcp_readable(tags[i].s);
                if (!tags[i].s->dead && (ev & POLLOUT)) flush_out(tags[i].s);
                break;
            case PK_UDP:
                if (!tags[i].s->dead) on_host_udp_readable(tags[i].s);
                break;
            }
        }

        if (g_role == ROLE_CLIENT) {
            double t = now_sec();
            for (s = g_sessions; s; s = s->next) {
                if (t - s->last >= IDLE_TIMEOUT) s->dead = 1;
            }
        }
        session_reap();
    }
}

/**
 * ## `usage`
 *
 * 使い方を表示して終了する。
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `prog` | `const char *` | プログラム名 (`argv[0]`) |
 *
 * **戻り値**: なし (戻らない)
 */
static void usage(const char *prog)
{
    fprintf(stderr,
            "使い方: %s {host|client} [--offset N] [--ports P1,P2,...]\n"
            "  --offset  中継用 TCP ポート = UDP ポート + offset (既定 10000)\n"
            "  --ports   中継する UDP ポート (既定 47998,47999,48000,48002)\n",
            prog);
    exit(2);
}

/**
 * ## `main`
 *
 * | 引数 | 型 | 意味 |
 * | --- | --- | --- |
 * | `argc` | `int` | 引数の数 |
 * | `argv` | `char **` | 引数 (`mode`, `--offset`, `--ports`) |
 *
 * | 戻り値 | 意味 |
 * | --- | --- |
 * | `0` | 正常終了 (実際には `event_loop()` から戻らない) |
 * | `1` | 実行時エラー |
 * | `2` | 引数エラー |
 */
int main(int argc, char **argv)
{
    int offset = 10000;
    char ports_str[256] = "47998,47999,48000,48002";
    int ports[MAX_PORTS];
    int nports = 0, i, count = 0;
    char *tok;

    if (argc < 2) usage(argv[0]);
    if (strcmp(argv[1], "host") == 0) g_role = ROLE_HOST;
    else if (strcmp(argv[1], "client") == 0) g_role = ROLE_CLIENT;
    else usage(argv[0]);

    for (i = 2; i < argc; i++) {
        if (strcmp(argv[i], "--offset") == 0 && i + 1 < argc) {
            offset = atoi(argv[++i]);
        } else if (strcmp(argv[i], "--ports") == 0 && i + 1 < argc) {
            snprintf(ports_str, sizeof ports_str, "%s", argv[++i]);
        } else {
            usage(argv[0]);
        }
    }

    for (tok = strtok(ports_str, ","); tok; tok = strtok(NULL, ",")) {
        int p = atoi(tok);
        if (p < 1 || p + offset > 65535 || nports >= MAX_PORTS) die("ポート指定が不正です");
        ports[nports++] = p;
    }
    if (nports == 0) die("ポート指定が不正です");

    net_init();

    for (i = 0; i < nports; i++) {
        if (g_role == ROLE_HOST) {
            add_host_listener(ports[i], offset);
            count++;
        } else {
            count += add_client_listener(ports[i], offset, 0);
            count += add_client_listener(ports[i], offset, 1);
        }
    }
    if (count == 0) die("client: 待ち受けできるポートがありません");

    event_loop();
    return 0;
}
