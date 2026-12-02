"""scrapling_net の柵。"""
import types, sys
import scrapling_net.fetch as sf
from scrapling_net.result import 失敗か


class _Page:
    def __init__(self, status, text):
        self.status, self._t = status, text
    def get_all_text(self, ignore_tags=()):
        return self._t
    def css(self, sel):
        return []


def _with_page(monkeypatch, page):
    fake = types.ModuleType("scrapling.fetchers")
    class F:
        @staticmethod
        def get(*a, **k): return page
        @staticmethod
        def fetch(*a, **k): return page
    fake.Fetcher = fake.StealthyFetcher = fake.DynamicFetcher = F
    monkeypatch.setitem(sys.modules, "scrapling", types.ModuleType("scrapling"))
    monkeypatch.setitem(sys.modules, "scrapling.fetchers", fake)


def test_空の本文は失敗(monkeypatch):
    _with_page(monkeypatch, _Page(200, "  \n "))
    r = sf._fetch("https://example.com/", "http", None, 10)
    assert 失敗か(r) and "本文が空" in r


def test_本文があれば成功(monkeypatch):
    _with_page(monkeypatch, _Page(200, "hello"))
    r = sf._fetch("https://example.com/", "http", None, 10)
    assert not 失敗か(r) and "hello" in r


def test_css0件は失敗にしない(monkeypatch):
    _with_page(monkeypatch, _Page(200, ""))
    r = sf._fetch("https://example.com/", "http", "h3", 10)
    assert not 失敗か(r) and "hit=0件" in r
