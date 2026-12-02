# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
import pytest

import scrapling_net.fetch as sf
from scrapling_net.result import 失敗か

改 = chr(10)
取れた = 'status=200 mode=http url=u' + 改 + '本文'
ACT = [{'do': 'click', 'target': '#a'}]


def _頭(r):
    return str(r).splitlines()[0]


def _読み(monkeypatch, 返り, **k):
    monkeypatch.setattr(sf, '_一段', lambda *a: 返り)
    monkeypatch.setattr(sf, '_覚える', lambda *a: None)
    return sf.scrapling_net('https://a/', **k)


def _操作(monkeypatch, 返り, act=ACT):
    monkeypatch.setattr(sf, '_操作して取る', lambda *a: 返り)
    return sf.scrapling_net('https://a/', act=act)


def test_取れたら成功で本文は残る(monkeypatch):
    r = _読み(monkeypatch, 取れた)
    assert _頭(r).startswith('状態: 成功（') and not 失敗か(r)
    assert r.endswith(取れた)


def test_描画後に取れたら成功(monkeypatch):
    r = _読み(monkeypatch, sf.取得('0件の分類: httpで見えていない（http=0件・browser=2件）' + 改 + 'status=200 mode=browser', sf.分_見えていない), css='a')
    assert _頭(r).startswith('状態: 成功（') and '描画' in _頭(r)


def test_取れなければ失敗で型と種類が残る(monkeypatch):
    r = _読み(monkeypatch, sf._道具の失敗('scrapling_net 失敗: 壁のページだった', 種類='外部'))
    assert _頭(r).startswith('状態: 失敗（') and '壁のページだった' in _頭(r)
    assert 失敗か(r) and r.種類 == '外部'


def test_読みの時間切れは失敗(monkeypatch):
    r = _読み(monkeypatch, sf._道具の失敗('scrapling_net 失敗: TimeoutError', 種類='時間切れ'))
    assert _頭(r).startswith('状態: 失敗（') and r.種類 == '時間切れ'


@pytest.mark.parametrize('末尾, css, 分類', [
    ('0件の分類: 描画後も無い（http=0件・browser=0件）', 'a', sf.分_描画後も無い),
    ('0件の分類: 確かめられなかった（起動できない）', 'a', sf.分_0件不明),
    ('本文の分類: 描画後も薄い（http=7字・browser=7字）', '', sf.分_薄い),
    ('本文の分類: 確かめられなかった（起動できない）', '', sf.分_本文不明),
])
def test_分類が残る取得は未確認(monkeypatch, 末尾, css, 分類):
    r = _読み(monkeypatch, sf.取得('status=200 mode=http url=u' + 改 + 末尾, 分類), css=css)
    assert _頭(r).startswith('状態: 未確認（') and not 失敗か(r)
    assert 末尾 in r


def test_描画後も無いの意味に不在の証明ではないと書く(monkeypatch):
    r = _読み(monkeypatch, sf.取得('status=200' + 改 + '0件の分類: 描画後も無い', sf.分_描画後も無い), css='a')
    assert '不在の証明' in _頭(r)


def test_比べていない0件も未確認(monkeypatch):
    r = _読み(monkeypatch, sf.取得('status=200 mode=stealth url=u' + 改 + "css='a' hit=0件", sf.分_比べていない), css='a', mode='stealth')
    assert _頭(r).startswith('状態: 未確認（')


def test_本文の途中に印があっても未確認にしない(monkeypatch):
    本文 = 'status=200 mode=http url=u' + 改 + '0件の分類: 描画後も無い' + 改 + "css='a' hit=0件" + 改 + '続き'
    r = _読み(monkeypatch, 本文)
    assert _頭(r).startswith('状態: 成功（')


def test_操作が効いて取れたら成功(monkeypatch):
    r = _操作(monkeypatch, '段 0: 〔送った: click #a〕〔確かめ: 変わった〕' + 改 + 'status=? mode=act url=u' + 改 + '本文')
    assert _頭(r).startswith('状態: 成功（') and not 失敗か(r)


def test_最後の段が変わらなければ未確認(monkeypatch):
    r = _操作(monkeypatch, sf.取得('段 0: 〔送った: click #a〕〔確かめ: 変わらない〕' + 改 + 'status=? mode=act url=u' + 改 + '本文', sf.分_最後変わらず))
    assert _頭(r).startswith('状態: 未確認（') and not 失敗か(r)


def test_hoverが変わらないのは未確認にしない(monkeypatch):
    act = [{'do': 'hover', 'target': '#a'}]
    r = _操作(monkeypatch, '段 0: 〔送った: hover #a〕〔確かめ: 変わらない〕' + 改 + 'status=? mode=act url=u' + 改 + '本文', act)
    assert _頭(r).startswith('状態: 成功（')


def test_操作の結果が分からなければ未確認で失敗の型は残る(monkeypatch):
    r = _操作(monkeypatch, sf._道具の失敗('scrapling_net: 段 0 の結果が分からないので止めた', 種類='時間切れ'))
    assert _頭(r).startswith('状態: 未確認（') and 失敗か(r) and r.種類 == '時間切れ'


def test_途中で変わらず止まったら未確認で失敗の型は残る(monkeypatch):
    r = _操作(monkeypatch, sf._分類つき失敗('scrapling_net: 段 0 で何も変わらなかったので次へ進まなかった', '外部', sf.分_操作不明))
    assert _頭(r).startswith('状態: 未確認（') and 失敗か(r) and r.種類 == '外部'


def test_操作の入力の不備は失敗(monkeypatch):
    r = _操作(monkeypatch, sf._道具の失敗('scrapling_net: 段 0: click には target が要る', 種類='入力'))
    assert _頭(r).startswith('状態: 失敗（') and r.種類 == '入力'


def test_梯子でも札は一番上に一枚(monkeypatch):
    monkeypatch.setattr(sf, '_段の順', lambda url: ['http'])
    r = _読み(monkeypatch, 取れた, mode='auto')
    assert _頭(r).startswith('状態: 成功（') and r.count('状態:') == 1 and '[梯子] http✓' in r


def test_成績へは札の無い結果を渡す(monkeypatch):
    渡した = []
    monkeypatch.setattr(sf, '_一段', lambda *a: 取れた)
    monkeypatch.setattr(sf, '_覚える', lambda url, 段, r: 渡した.append(r))
    sf.scrapling_net('https://a/')
    assert 渡した == [取れた]


def test_認証の画面を直に頼んだ時は判定を掛けていないと書く(monkeypatch):
    monkeypatch.setattr(sf, '_一段', lambda *a: 取れた)
    monkeypatch.setattr(sf, '_覚える', lambda *a: None)
    r = sf.scrapling_net('https://a.example/login')
    assert _頭(r).startswith('状態: 成功（') and '判定は掛けていない' in _頭(r)


def _本物に近い操作(monkeypatch, 着いた, html):
    monkeypatch.setattr(sf._ab, 'agent_browser', lambda action, **k: '〔開いた〕' if action == 'open' else '〔送った: click #a〕〔確かめ: 変わった〕')
    monkeypatch.setattr(sf._ab, '_ページのHTML', lambda *a: html)
    monkeypatch.setattr(sf._ab, '_今のURL', lambda *a: 着いた)
    monkeypatch.setattr(sf._ab, '_パスワード欄か', lambda *a: False)
    monkeypatch.setattr(sf._ab, '_今のステータス', lambda *a: 200)
    monkeypatch.setattr(sf, '_壁の前で待つ', lambda *a: '')
    return sf.scrapling_net('https://a.example/', act=ACT)


def test_操作の後にログイン画面へ着いたら未確認(monkeypatch):
    r = _本物に近い操作(monkeypatch, 'https://a.example/login', '<html><body>ログイン<input type="password"></body></html>')
    assert _頭(r).startswith('状態: 未確認（') and 'ログイン画面' in _頭(r) and not 失敗か(r)


def test_操作の後が普通のページなら成功(monkeypatch):
    r = _本物に近い操作(monkeypatch, 'https://a.example/next', '<html><body>次のページ</body></html>')
    assert _頭(r).startswith('状態: 成功（')
