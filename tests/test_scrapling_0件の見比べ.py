# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
import sys
import types

import scrapling_net.fetch as sf
from scrapling_net.result import 失敗か

見えていない = "0件の分類: httpで見えていない"
描画後も無い = "0件の分類: 描画後も無い"
確かめられず = "0件の分類: 確かめられなかった"


class _要素:
    def __init__(self, t):
        self._t = t

    def get_all_text(self, strip=False):
        return self._t


class _Page:
    def __init__(self, hits=(), status=200, html="<html></html>"):
        self.status, self._hits, self.html_content = status, list(hits), html

    def css(self, sel):
        return self._hits

    def get_all_text(self, ignore_tags=()):
        return "本文"


def _偽(monkeypatch, http, browser):
    呼び = []

    class Fetcher:
        @staticmethod
        def get(*a, **k):
            return http

    class Stealthy:
        @staticmethod
        def fetch(*a, **k):
            return http

    class Dynamic:
        @staticmethod
        def fetch(*a, **k):
            呼び.append("browser")
            if isinstance(browser, Exception):
                raise browser
            return browser

    fake = types.ModuleType("scrapling.fetchers")
    fake.Fetcher, fake.StealthyFetcher, fake.DynamicFetcher = Fetcher, Stealthy, Dynamic
    monkeypatch.setitem(sys.modules, "scrapling", types.ModuleType("scrapling"))
    monkeypatch.setitem(sys.modules, "scrapling.fetchers", fake)
    return 呼び


def test_見えていないだけなら描画後の要素を返す(monkeypatch):
    _偽(monkeypatch, _Page(), _Page([_要素("描画後"), _要素("二つ目")]))
    r = sf._fetch("https://a/", "http", "a", 10)
    assert not 失敗か(r)
    assert 見えていない in r and "http=0件" in r and "browser=2件" in r and "- 描画後" in r


def test_描画後も0件なら描画後も無いと分類する(monkeypatch):
    _偽(monkeypatch, _Page(), _Page())
    r = sf._fetch("https://a/", "http", "a", 10)
    assert not 失敗か(r)
    assert 描画後も無い in r and "hit=0件" in r and "browser=0件" in r


def test_確かめが落ちたら無いと言わない(monkeypatch):
    _偽(monkeypatch, _Page(), RuntimeError("起動できない"))
    r = sf._fetch("https://a/", "http", "a", 10)
    assert not 失敗か(r)
    assert 確かめられず in r and "hit=0件" in r and "起動できない" in r
    assert 描画後も無い not in r and "browser=0件" not in r


def test_描画後が壁なら確かめられなかったと分類する(monkeypatch):
    _偽(monkeypatch, _Page(), _Page(html="<title>Just a moment...</title>"))
    r = sf._fetch("https://a/", "http", "a", 10)
    assert not 失敗か(r)
    assert 確かめられず in r and 描画後も無い not in r and "browser=0件" not in r


def test_httpで当たればブラウザを立てない(monkeypatch):
    呼び = _偽(monkeypatch, _Page([_要素("有る")]), _Page())
    r = sf._fetch("https://a/", "http", "a", 10)
    assert "- 有る" in r and "0件の分類" not in r and 呼び == []


def test_cssが無ければブラウザを立てない(monkeypatch):
    呼び = _偽(monkeypatch, _Page(), _Page())
    r = sf._fetch("https://a/", "http", None, 10)
    assert "本文" in r and 呼び == []


def test_ブラウザの段では見比べない(monkeypatch):
    呼び = _偽(monkeypatch, _Page(), _Page())
    r = sf._fetch("https://a/", "stealth", "a", 10)
    assert "hit=0件" in r and "0件の分類" not in r and 呼び == []


def test_httpの失敗は見比べない(monkeypatch):
    呼び = _偽(monkeypatch, _Page(status=404), _Page())
    r = sf._fetch("https://a/", "http", "a", 10)
    assert 失敗か(r) and 呼び == []


def test_要素が出るまで待ってから数える(monkeypatch):
    _偽(monkeypatch, _Page(), _Page())
    引数 = {}

    class D:
        @staticmethod
        def fetch(url, **k):
            引数.update(k)
            return _Page()

    monkeypatch.setattr(sys.modules["scrapling.fetchers"], "DynamicFetcher", D)
    r = sf._fetch("https://a/", "http", "a", 10)
    assert 引数["wait_selector"] == "a" and 引数["timeout"] == sf._描画の待ちms
    assert 描画後も無い in r and "8秒待った" in r


def test_確かめの分だけ外の時間切れを延ばす():
    余裕 = sf._見比べの余裕
    assert sf._外の待ち('http', 'a', 10) == 10 + 余裕
    assert sf._外の待ち('http', 'a', 1) == 10 + 余裕
    assert sf._外の待ち('http', '', 10) == 10 + 余裕
    assert sf._外の待ち('stealth', 'a', 10) == 10


def test_待ち切れの行だけ落とす():
    import logging
    f = sf._待ち切れの行を落とす()

    def 行(文):
        return logging.LogRecord('scrapling', logging.ERROR, '', 0, 文, None, None)

    assert not f.filter(行('Error waiting for selector a: Timeout'))
    assert f.filter(行('Failed to fetch'))


def test_行を落とす札は一枚だけ():
    import logging
    sf._待ち切れの行を黙らせる()
    sf._待ち切れの行を黙らせる()
    log = logging.getLogger('scrapling')
    assert sum(type(f).__name__ == '_待ち切れの行を落とす' for f in log.filters) == 1
