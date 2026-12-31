# scrapling-net

[![scrapling-net MCP server](https://glama.ai/mcp/servers/su-mi-ka/scrapling-net/badges/score.svg)](https://glama.ai/mcp/servers/su-mi-ka/scrapling-net)

エージェント向けの、ページ取得とブラウザ操作の MCP サーバーです。

An MCP server for agents that fetches pages (escalating from plain HTTP to stealth browsers only when a page blocks) and can run simple browser actions before fetching.

- 壁に当たった時だけ重い手段へ登ります（http → stealth → browser → nodriver → byparr）。登る順番はホストごとの成績から学びます。
- 返りの頭に `状態: 成功 / 失敗 / 未確認` の札を付けます。ログイン画面へ飛ばされた取得や、検索の0件を成功と言いません。
- 「送った」と「効いた」を分けます。操作（`act`）の判定は 変わった／変わらない／分からない の三つです。

## 使い始める / Quick start

`uv` があれば、クローンせずに一行で足せます（Claude Code の例）。普通のページはこれだけで取れます。

With `uv` installed, one line is enough. No clone needed. Plain pages work right away (Claude Code shown here).

```
claude mcp add scrapling-net -- uvx --from git+https://github.com/su-mi-ka/scrapling-net scrapling-net-mcp
```

最初の一回だけは部品を取り寄せるので、回線によっては30秒を超え、Claude Code に「繋がらない」と出ることがあります。先にこの一行を打っておくと、すぐ起きます。

The very first start downloads the dependencies. On a slow line that can pass Claude Code's 30-second startup limit and show up as a failed connection. Run this once beforehand and it starts right away.

```
uvx --from git+https://github.com/su-mi-ka/scrapling-net python -V
```

`https://example.com` を取ると、こう返ります。一行目が札です。

Fetching `https://example.com` returns this. The first line is the verdict: `成功` (got the page), `失敗` (did not), `未確認` (cannot tell).

```
状態: 成功（ページを取れた。壁・ログイン画面・空の本文の印は機械の判定で出なかった）
status=200 mode=http url=https://example.com
Example Domain
```

### Docker

ブラウザまで全部入った箱もあります。`act`（ページの操作）と、`byparr` 以外の取り方がそのまま動きます。大きさは約 0.8GB です。

There is also a container with the browsers already inside. `act` and every mode except `byparr` work out of the box. It is about 0.8 GB to download.

```
docker pull ghcr.io/su-mi-ka/scrapling-net:0.1.0
claude mcp add scrapling-net -- docker run -i --rm --shm-size=1g ghcr.io/su-mi-ka/scrapling-net:0.1.0
```

`--rm` で毎回まっさらになるので、登る順番の学習は残りません。残したい時は `-v scrapling-net:/home/agent/.scrapling_net` を足します。

With `--rm` each run starts fresh, so what it learned about each host is not kept. Add `-v scrapling-net:/home/agent/.scrapling_net` to keep it.

### クローンして使う / From a clone

ブロックされるページのためにブラウザも使う時は、クローンして setup を走らせます。

To let it escalate to real browsers, clone the repository and run setup, which downloads them.

```
git clone https://github.com/su-mi-ka/scrapling-net
cd scrapling-net
powershell -ExecutionPolicy Bypass -File setup.ps1   # Windows
./setup.sh                                           # Linux / macOS
uv run --frozen scrapling-net-mcp
```

## 環境変数

- `SCRAPLING_NET_HOME`: 成績やプロファイルの置き場（既定 `~/.scrapling_net`）
- `AGENT_BROWSER_BIN`: agent-browser の実行ファイル（`act` を使う時に要ります）
- `SCRAPLING_NET_BYPARR_URL`: Byparr の口（既定 `http://127.0.0.1:8191`）
- `SCRAPLING_NET_DETOUR_LEARN=0`: 順番の学習を止めます

MCP クライアントの設定例は `mcp.example.json` にあります。

## 必要な物

- `uv` と Python 3.11 以上
- `act` を使うなら `npm` と Chrome（setup が `agent-browser` を入れます）
- Linux で `sudo` が無くても `setup.sh` は最後まで進みます。OS の部品だけ入らないので、その時は管理者に頼む一行を出します
- `setup` はブラウザも落とします。大きさは Scrapling の版と機体で変わります
- `mode=byparr` は Byparr を別に立てた時だけ使えます

## Glama

Glama の目録にも載っています。入れる前に、道具の一覧と点数を見られます。

This server is also [listed on Glama](https://glama.ai/mcp/servers/su-mi-ka/scrapling-net), where you can browse its tool and check the quality score before installing it.

## License

MIT（`LICENSE`）。
