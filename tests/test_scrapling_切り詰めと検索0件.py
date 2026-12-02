# -*- coding: utf-8 -*-
'''2026-11-05: 切り詰め・要素の取りこぼし・検索0件を 成功 と言わない。'''
import pytest

import scrapling_net.fetch as sf
from scrapling_net.result import 失敗か

長い = 'あ' * 9000


def _返す(html, url='https://a.example/', css=None):
    return sf._ページを返す(sf._生のページ(200, html), url, 'http', css)


def _頭(r):
    return str(r).splitlines()[0]


def test_短い本文は取れた():
    assert sf._分類(_返す('<html><body><p>本文</p></body></html>')) == sf.分_取れた


def test_本文を切り詰めたら分類が付く():
    r = _返す(f'<html><body><p>{長い}</p></body></html>')
    assert sf._分類(r) == sf.分_切り詰め and not 失敗か(r)


def test_要素の本文を切り詰めたら分類が付く():
    r = _返す(f'<html><body><div id="a">{長い}</div></body></html>', css='#a')
    assert sf._分類(r) == sf.分_切り詰め


def test_四十件を超えた要素は落とした数を書いて分類が付く():
    html = '<html><body>' + '<p>x</p>' * 41 + '</body></html>'
    r = _返す(html, css='p')
    assert sf._分類(r) == sf.分_切り詰め and '41件中40件' in r


def test_ちょうど四十件は取れた():
    html = '<html><body>' + '<p>x</p>' * 40 + '</body></html>'
    assert sf._分類(_返す(html, css='p')) == sf.分_取れた


@pytest.mark.parametrize('url, 本文', [
    ('https://www.google.com/search?q=x', '約 0 件'),
    ('https://www.bing.com/search?q=x', '約 0 件の結果'),
    ('https://www.google.com/search?q=x', '一致する情報は見つかりませんでした'),
])
def test_検索の0件は分類が付く(url, 本文):
    r = _返す(f'<html><body><p>{本文}</p></body></html>', url=url)
    assert sf._分類(r) == sf.分_検索0件 and not 失敗か(r)


@pytest.mark.parametrize('url, 本文', [
    ('https://a.example/article', '約 0 件'),
    ('https://www.google.com/search?q=x', '約 10 件'),
    ('https://www.bing.com/search?q=x', 'この検索を処理できません'),
])
def test_検索の0件と言えないものは取れた(url, 本文):
    r = _返す(f'<html><body><p>{本文}</p></body></html>', url=url)
    assert sf._分類(r) == sf.分_取れた


@pytest.mark.parametrize('分類', ['分_切り詰め', '分_検索0件', '分_見えて切り詰め'])
def test_札は未確認で本文は残る(monkeypatch, 分類):
    monkeypatch.setattr(sf, '_一段', lambda *a: sf.取得('本文', getattr(sf, 分類)))
    monkeypatch.setattr(sf, '_覚える', lambda *a: None)
    r = sf.scrapling_net('https://a.example/')
    assert _頭(r).startswith('状態: 未確認（') and r.endswith('本文') and not 失敗か(r)


def test_成績の数え方():
    assert sf._成否の札('http', sf.取得('x', sf.分_切り詰め)) == [('http', True, '')]
    assert sf._成否の札('http', sf.取得('x', sf.分_検索0件)) == []
    assert sf._成否の札('http', sf.取得('x', sf.分_見えて切り詰め)) == [('http', False, '描画前は見えない'), ('browser', True, '')]


def _描画を差す(monkeypatch, html):
    from scrapling.fetchers import DynamicFetcher

    monkeypatch.setattr(DynamicFetcher, 'fetch', lambda *a, **k: sf._生のページ(200, html))


def test_0件の見比べで描画後が切り詰めなら両方残る(monkeypatch):
    _描画を差す(monkeypatch, f'<html><body><p>{長い}</p></body></html>')
    r = sf._0件を見比べる('status=200', 'https://a.example/', 'p')
    assert sf._分類(r) == sf.分_見えて切り詰め and 'httpで見えていない' in r


def test_本文の見比べで描画後が切り詰めなら両方残る(monkeypatch):
    _描画を差す(monkeypatch, f'<html><body><p>{長い}</p></body></html>')
    r = sf._本文を見比べる('status=200', 'https://a.example/', '<html></html>')
    assert sf._分類(r) == sf.分_見えて切り詰め and 'httpで見えていない' in r


def test_梯子は描画で切り詰めた時もbrowserの跡を残す(monkeypatch):
    monkeypatch.setattr(sf, '_段の順', lambda url: ['http'])
    monkeypatch.setattr(sf, '_一段', lambda *a: sf.取得('本文', sf.分_見えて切り詰め))
    monkeypatch.setattr(sf, '_覚える', lambda *a: None)
    r = sf.scrapling_net('https://a.example/', mode='auto')
    assert _頭(r).startswith('状態: 未確認（') and 'browser✓' in r


def test_描画後が検索0件なら検索0件のまま():
    assert sf._描画の分類(sf.取得('x', sf.分_検索0件)) == sf.分_検索0件
