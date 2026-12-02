# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
import asyncio
import sys
import types

import scrapling_net.fetch as sf


def _偽のnodriver(monkeypatch, 残す):
    async def 回り続ける():
        while True:
            await asyncio.sleep(3600)

    class Tab:
        async def sleep(self, s):
            await asyncio.sleep(0)

        async def get_content(self):
            return '<html><body>本文</body></html>'

    class Browser:
        async def get(self, url):
            return Tab()

        def stop(self):
            残す.append(asyncio.get_event_loop().create_task(回り続ける()))

    async def start(headless=True):
        return Browser()

    m = types.ModuleType('nodriver')
    m.start = start
    monkeypatch.setitem(sys.modules, 'nodriver', m)


def test_呼び出しの後にタスクが残らない(monkeypatch):
    残す = []
    _偽のnodriver(monkeypatch, 残す)
    page = sf._nodriver_page('https://a/', 10)
    assert '本文' in page.html_content
    assert 残す and all(t.done() for t in 残す)


def test_loopを畳むと閉じる():
    loop = asyncio.new_event_loop()

    async def 回り続ける():
        while True:
            await asyncio.sleep(3600)

    t = loop.create_task(回り続ける())
    sf._ループを畳む(loop)
    assert t.done() and loop.is_closed()
