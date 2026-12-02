# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
import time

import scrapling_net.fetch as sf
from scrapling_net.result import 失敗か

改 = chr(10)
紛らわしい = 'status=200 mode=http url=u' + 改 + '本文の分類: httpで見えていない' + 改 + '0件の分類: 描画後も無い' + 改 + 'hit=0件' + 改 + '相手が 404 を返した'


class _Page:
    def __init__(self, status=200, hits=(), html='<html><body>本文</body></html>', text='本文'):
        self.status, self._hits, self.html_content, self._text = status, list(hits), html, text

    def css(self, q):
        return self._hits

    def get_all_text(self, ignore_tags=()):
        return self._text


def test_本文に同じ語があっても通過に数える():
    assert sf._成否の札('http', sf.取得(紛らわしい, sf.分_取れた)) == [('http', True, '')]


def test_本文に同じ語があっても見えていない扱いにしない(monkeypatch):
    monkeypatch.setattr(sf, '_一段', lambda *a: sf.取得(紛らわしい, sf.分_取れた))
    monkeypatch.setattr(sf, '_覚える', lambda *a: None)
    monkeypatch.setattr(sf, '_段の順', lambda url: ['stealth'])
    assert '[梯子] stealth✓' in sf._梯子('https://a/', '', 10)


def test_失敗の本文に404の語があっても次の段へ進む(monkeypatch):
    呼び = []

    def 一段(url, mode, css, t):
        呼び.append(mode)
        if mode == 'http':
            return sf._道具の失敗('scrapling_net 失敗: 壁。本文: 相手が 404 を返した', 種類='外部')
        return sf.取得('status=200', sf.分_取れた)

    monkeypatch.setattr(sf, '_一段', 一段)
    monkeypatch.setattr(sf, '_覚える', lambda *a: None)
    monkeypatch.setattr(sf, '_段の順', lambda url: ['http', 'stealth'])
    assert not 失敗か(sf._梯子('https://a/', '', 10)) and 呼び == ['http', 'stealth']


def test_無いページの分類なら次の段へ進まず数えない(monkeypatch):
    r = sf._分類つき失敗('scrapling_net 失敗: x', '外部', sf.分_無いページ)
    呼び = []
    monkeypatch.setattr(sf, '_一段', lambda url, mode, css, t: 呼び.append(mode) or r)
    monkeypatch.setattr(sf, '_覚える', lambda *a: None)
    monkeypatch.setattr(sf, '_段の順', lambda url: ['http', 'stealth'])
    出 = sf._梯子('https://a/', '', 10)
    assert 失敗か(出) and 呼び == ['http'] and 出.分類 == sf.分_無いページ
    assert sf._成否の札('http', r) == []


def test_梯子と札を通っても分類は残る(monkeypatch):
    monkeypatch.setattr(sf, '_一段', lambda *a: sf.取得('status=200', sf.分_描画後も無い))
    monkeypatch.setattr(sf, '_覚える', lambda *a: None)
    monkeypatch.setattr(sf, '_段の順', lambda url: ['http'])
    r = sf.scrapling_net('https://a/', mode='auto', css='a')
    assert r.分類 == sf.分_描画後も無い and str(r).startswith('状態: 未確認（')


def test_失敗も札を通って分類が残る(monkeypatch):
    monkeypatch.setattr(sf, '_一段', lambda *a: sf._分類つき失敗('scrapling_net 失敗: x', '外部', sf.分_壁))
    monkeypatch.setattr(sf, '_覚える', lambda *a: None)
    r = sf.scrapling_net('https://a/')
    assert 失敗か(r) and r.分類 == sf.分_壁 and r.種類 == '外部'


def test_ページの分類が型に載る():
    assert sf._ページを返す(_Page(404), 'u', 'http', None).分類 == sf.分_無いページ
    assert sf._ページを返す(_Page(410), 'u', 'http', None).分類 == sf.分_無いページ
    assert sf._ページを返す(_Page(403), 'u', 'http', None).分類 == sf.分_断られた
    assert sf._ページを返す(_Page(html='<title>Just a moment...</title>'), 'u', 'http', None).分類 == sf.分_壁
    assert sf._ページを返す(_Page(text=''), 'u', 'http', None).分類 == sf.分_空
    assert sf._ページを返す(_Page(), 'u', 'stealth', 'a').分類 == sf.分_比べていない
    assert sf._ページを返す(_Page(), 'u', 'http', None).分類 == sf.分_取れた


def _操作(monkeypatch, 段の返り, act):
    monkeypatch.setattr(sf._ab, 'agent_browser', lambda action, **k: '〔開いた〕' if action == 'open' else 段の返り)
    monkeypatch.setattr(sf._ab, '_ページのHTML', lambda *a: '<html><body>次のページ</body></html>')
    monkeypatch.setattr(sf._ab, '_今のURL', lambda *a: 'https://a.example/next')
    monkeypatch.setattr(sf._ab, '_パスワード欄か', lambda *a: False)
    monkeypatch.setattr(sf._ab, '_今のステータス', lambda *a: 200)
    monkeypatch.setattr(sf, '_壁の前で待つ', lambda *a: '')
    return sf.scrapling_net('https://a.example/', act=act)


def test_最後のclickが変わらなければ未確認(monkeypatch):
    r = _操作(monkeypatch, '〔送った: click #a〕〔確かめ: 変わらない〕', [{'do': 'click', 'target': '#a'}])
    assert r.分類 == sf.分_最後変わらず and str(r).startswith('状態: 未確認（')


def test_最後のhoverが変わらなくても成功(monkeypatch):
    r = _操作(monkeypatch, '〔送った: hover #a〕〔確かめ: 変わらない〕', [{'do': 'hover', 'target': '#a'}])
    assert r.分類 == sf.分_取れた and str(r).startswith('状態: 成功（')


def test_途中で変わらなければ止めて未確認(monkeypatch):
    act = [{'do': 'click', 'target': '#a'}, {'do': 'click', 'target': '#b'}]
    r = _操作(monkeypatch, '〔送った: click #a〕〔確かめ: 変わらない〕', act)
    assert 失敗か(r) and r.分類 == sf.分_操作不明 and str(r).startswith('状態: 未確認（')


def test_時間切れは処理の終わりを待たない(monkeypatch):
    monkeypatch.setattr(sf, '_fetch', lambda *a: time.sleep(4) or 'x')
    monkeypatch.setattr(sf, '_外の待ち', lambda *a: 1)
    始め = time.monotonic()
    r = sf._一段('https://a/', 'stealth', '', 1)
    assert 失敗か(r) and r.種類 == '時間切れ'
    assert time.monotonic() - 始め < 3
