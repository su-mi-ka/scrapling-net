# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
import json
import random
import sys
import types

import pytest

import scrapling_net.fetch as sf
from scrapling_net import detour as 迂回路
from scrapling_net.result import 失敗か

URL = 'https://a.example/x'
道 = ['net:http', 'net:stealth', 'net:nodriver', 'net:byparr', 'net:browser']


@pytest.fixture(autouse=True)
def _仮の蔵(tmp_path, monkeypatch):
    monkeypatch.setenv('SCRAPLING_NET_DETOUR_STORE', str(tmp_path / 'detours.json'))
    迂回路.忘れる()
    random.seed(20261104)
    yield
    迂回路.忘れる()


def _壁():
    return sf._道具の失敗('scrapling_net 失敗: 壁のページだった', 種類='外部')


def _偽(monkeypatch, 返り):
    呼び = []

    def 一段(url, mode, css, timeout_s):
        呼び.append(mode)
        return 返り.get(mode) or _壁()

    monkeypatch.setattr(sf, '_一段', 一段)
    return 呼び


def _場の行(道名, 場='a.example'):
    return 迂回路.見立て()['場の成績'][場][道名]


def test_ホストの取り出し():
    assert sf._場('https://A.Example:8443/x?y=1') == 'a.example'
    assert sf._場('これはURLではない') == ''


def test_学習前は渡された順のまま():
    for i in range(20):
        assert 迂回路.引く(道, 場='a.example', 乱=random.Random(i)) == 道


def test_学習前の梯子はhttpから登る(monkeypatch):
    呼び = _偽(monkeypatch, {'http': 'status=200'})
    r = sf.scrapling_net(URL, mode='auto')
    assert not 失敗か(r) and 呼び == ['http'] and 'http✓' in r


def test_通った段と弾かれた段をホストごとに覚える(monkeypatch):
    _偽(monkeypatch, {'stealth': 'status=200'})
    assert not 失敗か(sf.scrapling_net(URL, mode='auto'))
    assert _場の行('net:http')['弾'] == 1
    assert _場の行('net:stealth')['通'] == 1


def test_そのホストで通った段から登る(monkeypatch):
    for _ in range(25):
        迂回路.覚える('net:http', False, '壁', 場='a.example')
        迂回路.覚える('net:stealth', True, 場='a.example')
    先頭 = []
    for i in range(200):
        呼び = _偽(monkeypatch, {'http': 'status=200', 'stealth': 'status=200'})
        random.seed(i)
        assert not 失敗か(sf.scrapling_net(URL, mode='auto'))
        先頭.append(呼び[0])
    assert 先頭.count('stealth') >= 190


def test_ホストの記録は全体の成績より強い():
    for _ in range(25):
        迂回路.覚える('net:http', True, 場='b.example')
    for _ in range(25):
        迂回路.覚える('net:http', False, '壁', 場='a.example')
        迂回路.覚える('net:stealth', True, 場='a.example')
    assert 迂回路.引く(道, 場='a.example', 乱=random.Random(1))[0] == 'net:stealth'
    assert 迂回路.引く(道, 場='b.example', 乱=random.Random(1))[0] == 'net:http'


def test_記録の無いホストは全体の成績を借りる():
    for _ in range(25):
        迂回路.覚える('net:http', False, '壁', 場='a.example')
        迂回路.覚える('net:stealth', True, 場='a.example')
    先頭 = [迂回路.引く(道, 場='new.example', 乱=random.Random(i))[0] for i in range(200)]
    assert 先頭.count('net:stealth') > 先頭.count('net:http')


def test_弾かれ続けた道も消えず先頭になることがある():
    for _ in range(3):
        迂回路.覚える('net:http', False, '壁', 場='a.example')
        迂回路.覚える('net:stealth', True, 場='a.example')
    先頭 = set()
    for i in range(500):
        順 = 迂回路.引く(道, 場='a.example', 乱=random.Random(i))
        assert sorted(順) == sorted(道)
        先頭.add(順[0])
    assert 'net:http' in 先頭


def test_一度通っただけで重い道へ飛びにくい():
    迂回路.覚える('net:http', True, 場='a.example')
    先頭 = [迂回路.引く(道, 場='a.example', 乱=random.Random(i))[0] for i in range(500)]
    assert 先頭.count('net:http') >= 400


def test_無いページは道の失敗に数えず登らない(monkeypatch):
    呼び = _偽(monkeypatch, {'http': sf._分類つき失敗('scrapling_net 失敗: 相手が 404 を返した', '外部', sf.分_無いページ)})
    assert 失敗か(sf.scrapling_net(URL, mode='auto'))
    assert 呼び == ['http']
    assert 迂回路.見立て()['場の成績'] == {}


def test_部品が無い失敗は道の失敗に数えず先へ登る(monkeypatch):
    呼び = _偽(monkeypatch, {'http': sf._道具の失敗('部品が無い', 種類='環境'), 'stealth': 'status=200'})
    assert not 失敗か(sf.scrapling_net(URL, mode='auto'))
    assert 呼び == ['http', 'stealth']
    assert 'net:http' not in 迂回路.見立て()['場の成績']['a.example']


def test_見えていなかったらhttpの失敗とbrowserの成功に数える(monkeypatch):
    呼び = _偽(monkeypatch, {'http': sf.取得('0件の分類: httpで見えていない（http=0件・browser=2件）\nstatus=200 mode=browser', sf.分_見えていない)})
    r = sf.scrapling_net(URL, mode='auto', css='a')
    assert not 失敗か(r) and 呼び == ['http'] and 'browser✓' in r
    assert _場の行('net:http')['弾'] == 1
    assert _場の行('net:browser')['通'] == 1


def test_描画後も無いは道の成否に数えない(monkeypatch):
    _偽(monkeypatch, {'http': sf.取得('status=200\nhit=0件\n0件の分類: 描画後も無い（http=0件・browser=0件）', sf.分_描画後も無い)})
    assert not 失敗か(sf.scrapling_net(URL, mode='auto', css='a'))
    assert 迂回路.見立て()['場の成績'] == {}


def test_明示のmodeは覚えるが他の道へ行かない(monkeypatch):
    for _ in range(25):
        迂回路.覚える('net:http', True, 場='a.example')
    呼び = _偽(monkeypatch, {})
    assert 失敗か(sf.scrapling_net(URL, mode='stealth'))
    assert 呼び == ['stealth'] and _場の行('net:stealth')['弾'] == 1


def test_蔵が死んでいても梯子は動く(monkeypatch):
    def 転ぶ(*a, **k):
        raise RuntimeError('蔵が死んでいる')

    monkeypatch.setattr(迂回路, '覚える', 転ぶ)
    monkeypatch.setattr(迂回路, '引く', 転ぶ)
    呼び = _偽(monkeypatch, {'stealth': 'status=200'})
    assert not 失敗か(sf.scrapling_net(URL, mode='auto'))
    assert 呼び == ['http', 'stealth']


def test_退路で一行も効かない(monkeypatch):
    monkeypatch.setenv('SCRAPLING_NET_DETOUR_LEARN', '0')
    迂回路.覚える('net:http', False, '壁', 場='a.example')
    assert 迂回路.引く(道, 場='a.example') == 道
    assert 迂回路.見立て()['場の成績'] == {}


def test_古い記録は窓で薄まる():
    for _ in range(迂回路._場の窓 * 3):
        迂回路.覚える('net:http', False, '壁', 場='a.example')
    assert _場の行('net:http')['試'] <= 迂回路._場の窓


def test_ホストの数には上限がある(monkeypatch):
    monkeypatch.setattr(迂回路, '_場の上限', 2)
    for 場 in ('a.example', 'b.example', 'c.example'):
        迂回路.覚える('net:http', True, 場=場)
    場たち = 迂回路.見立て()['場の成績']
    assert 'a.example' not in 場たち and 'b.example' in 場たち and 'c.example' in 場たち


def test_場の成績は再読込を跨いで残り全体の形を壊さない(tmp_path):
    迂回路.覚える('net:http', True, 場='a.example')
    迂回路.忘れる()
    assert _場の行('net:http')['通'] == 1
    d = json.loads((tmp_path / 'detours.json').read_text(encoding='utf-8'))
    assert d['成績']['net:http']['通'] == 1 and d['場の成績']['a.example']['net:http']['通'] == 1


def test_描画後も無いの返りに不在の証明ではないと書く(monkeypatch):
    class _Page:
        status = 200
        html_content = '<html></html>'

        def css(self, q):
            return []

    class Dynamic:
        @staticmethod
        def fetch(*a, **k):
            return _Page()

    fake = types.ModuleType('scrapling.fetchers')
    fake.DynamicFetcher = Dynamic
    monkeypatch.setitem(sys.modules, 'scrapling', types.ModuleType('scrapling'))
    monkeypatch.setitem(sys.modules, 'scrapling.fetchers', fake)
    r = sf._0件を見比べる('http結果', URL, 'a')
    assert '描画後も無い' in r and '不在の証明にはならない' in r


def test_browserの段はcssの描画を待つ(monkeypatch):
    引数 = {}

    class _Page:
        status = 200
        html_content = '<html></html>'

        def css(self, q):
            return []

    class Dynamic:
        @staticmethod
        def fetch(url, **k):
            引数.update(k)
            return _Page()

    fake = types.ModuleType('scrapling.fetchers')
    fake.DynamicFetcher = Dynamic
    fake.Fetcher = fake.StealthyFetcher = object
    monkeypatch.setitem(sys.modules, 'scrapling', types.ModuleType('scrapling'))
    monkeypatch.setitem(sys.modules, 'scrapling.fetchers', fake)
    sf._fetch(URL, 'browser', 'a', 10)
    assert 引数['wait_selector'] == 'a'
