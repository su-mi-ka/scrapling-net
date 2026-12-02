# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
from scrapling_net import agent_browser as m
from scrapling_net.result import 失敗か


def _観(url="https://a/", title="A", tree="- link \"x\" [ref=e1]"):
    return {"url": url, "title": title, "tree": tree}


def test_同じなら変わらない():
    札, 行 = m._判定(_観(), _観())
    assert 札 == "変わらない" and 行 == []


def test_URLが変われば変わった():
    札, 行 = m._判定(_観(), _観(url="https://b/"))
    assert 札 == "変わった" and any("URL" in x for x in 行)


def test_ツリーだけ変わっても変わった():
    札, 行 = m._判定(_観(), _観(tree="- link \"x\" [ref=e1]\n- text \"保存しました\""))
    assert 札 == "変わった" and any("保存しました" in x for x in 行)


def test_観測が欠ければ分からない():
    assert m._判定(None, _観())[0] == "分からない"
    assert m._判定(_観(), None)[0] == "分からない"


def test_後が空ページなら分からない():
    assert m._判定(_観(), _観(url="https://b/", tree="(empty page)"))[0] == "分からない"


def test_outcome_unknownは時間切れの失敗():
    r = m._落ちた({"success": False, "error": "outcome_unknown: command may have run"}, "act click")
    assert 失敗か(r) and r.種類 == "時間切れ" and "分からない" in r


def test_知らないrefは入力の失敗():
    r = m._落ちた({"success": False, "error": "Unknown ref: e99"}, "act click")
    assert 失敗か(r) and r.種類 == "入力"


def test_引数の欠けは叩く前に失敗(monkeypatch):
    def 叩くな(*a, **k):
        raise AssertionError("CLI を叩いた")
    monkeypatch.setattr(m, "_叩く", 叩くな)
    for kw in ({"action": "open"}, {"action": "act", "do": "click"},
               {"action": "act", "do": "fill", "target": "#a"}, {"action": "act", "do": "nope"}):
        r = m.agent_browser(**kw)
        assert 失敗か(r) and r.種類 == "入力", kw


def test_バイナリが無ければ環境の失敗(monkeypatch):
    monkeypatch.setattr(m, "_BIN", "C:/nowhere/agent-browser.exe")
    # snapshot は一覧の取れずを文で返す作り＝open で型を見る
    r = m.agent_browser("open", url="https://example.com")
    assert 失敗か(r) and r.種類 == "環境"
