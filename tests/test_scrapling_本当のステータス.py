# -*- coding: utf-8 -*-
"""ステータスの読み取りの柵。"""
import pytest

from scrapling_net import agent_browser as ab
import scrapling_net.fetch as S

_HTML = '<html><body><h1>page</h1><p>' + 'x' * 50 + '</p></body></html>'


@pytest.mark.parametrize('値,出', [(200, 200), (404, 404), (0, '?'), (None, '?'), ('', '?'), ('404', '?'), (True, '?'), (-1, '?')])
def test_読めた数だけをステータスにする(値, 出):
    assert S._ステータスの値(値) == 出


def test_nodriverの404は失敗で蔵に入らない():
    r = S._ページを返す(S._生のページ(404, _HTML), 'http://x/', 'nodriver', None)
    assert S.失敗か(r) and S._分類(r) == S.分_無いページ
    assert S._成否の札('nodriver', r) == []


def test_nodriverの200は通過として学ぶ():
    r = S._ページを返す(S._生のページ(200, _HTML), 'http://x/', 'nodriver', None)
    assert not S.失敗か(r)
    assert S._成否の札('nodriver', r) == [('nodriver', True, '')]


def test_読めないステータスは未確認で蔵に入らない():
    r = S._ページを返す(S._生のページ('?', _HTML), 'http://x/', 'nodriver', None)
    assert not S.失敗か(r) and S._分類(r) == S.分_状態不明
    assert S._成否の札('nodriver', r) == []
    assert S._状態と意味(r, None, 'http://x/')[0] == '未確認'


def test_ブラウザからステータスを読む(monkeypatch):
    monkeypatch.setattr(ab, '_叩く', lambda *a, **k: {'success': True, 'data': {'result': 404}})
    assert ab._今のステータス() == 404
    monkeypatch.setattr(ab, '_叩く', lambda *a, **k: {'success': False, 'error': 'x'})
    assert ab._今のステータス() == '?'


def _操作の場(monkeypatch, status):
    def 道具(action, **k):
        return '〔開いた〕' if action == 'open' else '〔送った: click #a〕〔確かめ: 変わった〕'
    monkeypatch.setattr(ab, 'agent_browser', 道具)
    monkeypatch.setattr(ab, '_パスワード欄か', lambda *a, **k: False)
    monkeypatch.setattr(ab, '_ページのHTML', lambda *a, **k: _HTML)
    monkeypatch.setattr(ab, '_今のURL', lambda *a, **k: 'http://x/next')
    monkeypatch.setattr(ab, '_今のステータス', lambda *a, **k: status)
    return [{'do': 'click', 'target': '#a'}]


def test_操作の後の404は失敗(monkeypatch):
    r = S._操作して取る('http://x/', _操作の場(monkeypatch, 404), '')
    assert S.失敗か(r) and S._分類(r) == S.分_無いページ


def test_操作の後の200は成功(monkeypatch):
    r = S._操作して取る('http://x/', _操作の場(monkeypatch, 200), '')
    assert not S.失敗か(r) and S._分類(r) == S.分_取れた


def test_操作の後に読めなければ未確認(monkeypatch):
    act = _操作の場(monkeypatch, '?')
    r = S._操作して取る('http://x/', act, '')
    assert not S.失敗か(r)
    assert S._状態と意味(r, act, 'http://x/')[0] == '未確認'
