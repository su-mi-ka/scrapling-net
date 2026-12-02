import asyncio

from mcp.server.fastmcp import FastMCP

from scrapling_net.fetch import scrapling_net as _scrapling_net

mcp = FastMCP("scrapling-net")


@mcp.tool()
async def scrapling_net(url: str, mode: str = "http", css: str = "", timeout_s: int = 90, act: list[dict] | None = None) -> str:
    """ページを取る。必要なら取得の前に操作する。

    mode は http / stealth / browser / nodriver / byparr / auto。
    css を渡すと要素を抜き、省くと本文を返す。
    act は [{do, target, text, dialog}] の列で、mode=http の時だけ使える。
    返りの先頭に 状態: 成功/失敗/未確認 と意味が付く。
    """
    return str(await asyncio.to_thread(_scrapling_net, url, mode, css, timeout_s, act))


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
