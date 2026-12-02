import asyncio

from scrapling_net import server


def test_道具が一つ登録される():
    assert [t.name for t in asyncio.run(server.mcp.list_tools())] == ['scrapling_net']


def test_引数を渡して素の文字列で返す(monkeypatch):
    seen = []
    monkeypatch.setattr(server, '_scrapling_net', lambda *a: seen.append(a) or 'x')
    r = asyncio.run(server.scrapling_net('https://a/', act=[{'do': 'click'}]))
    assert r == 'x' and type(r) is str
    assert seen == [('https://a/', 'http', '', 90, [{'do': 'click'}])]
