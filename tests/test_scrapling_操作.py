# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
import asyncio

import pytest

import scrapling_net.fetch as sf
from scrapling_net.result import 失敗, 失敗か

HTML = "<html><body><h3>結果</h3></body></html>"


def _偽(monkeypatch, 返り, html=HTML):
    呼び = []
    残り = list(返り)

    def agent_browser(action, **kw):
        呼び.append((action, kw))
        return "〔開いた〕" if action == "open" else 残り.pop(0)

    def 取る(*a):
        呼び.append(("html", {}))
        return html

    monkeypatch.setattr(sf._ab, "agent_browser", agent_browser)
    monkeypatch.setattr(sf._ab, "_ページのHTML", 取る)
    monkeypatch.setattr(sf._ab, "_今のURL", lambda *a: "https://b/")
    monkeypatch.setattr(sf._ab, "_パスワード欄か", lambda *a: False)
    monkeypatch.setattr(sf._ab, "_今のステータス", lambda *a: 200)
    monkeypatch.setattr(sf._ab, "_フレームのHTML", 取る)
    monkeypatch.setattr(sf, "_壁の前で待つ", lambda *a: "")
    return 呼び


@pytest.mark.parametrize("act", [
    "click",
    [{"do": "nope"}],
    [{"do": "click"}],
    [{"do": "fill", "target": "#a"}],
    [{"do": "press"}],
    [{"do": "click", "target": "@e1"}],
    [{"do": "fill", "target": "input[type=password]", "text": "x"}],
])
def test_不備は開く前に止まる(monkeypatch, act):
    呼び = _偽(monkeypatch, [])
    r = sf.scrapling_net("https://a/", act=act)
    assert 失敗か(r) and r.種類 == "入力" and 呼び == []


def test_操作の後のページをcssで抜く(monkeypatch):
    呼び = _偽(monkeypatch, ["〔送った: click #a〕〔確かめ: 変わった〕" + chr(10) + "URL: x"])
    r = sf.scrapling_net("https://a/", css="h3", act=[{"do": "click", "target": "#a"}])
    assert not 失敗か(r)
    assert "段 0: 〔送った: click #a〕〔確かめ: 変わった〕" in r and "mode=act url=https://b/" in r and "- 結果" in r
    assert [c[0] for c in 呼び] == ["open", "act", "html"]


def test_失敗した段で止まり型が残る(monkeypatch):
    呼び = _偽(monkeypatch, ["〔送った: click #a〕〔確かめ: 変わった〕", 失敗("act click が失敗", 種類="外部")])
    r = sf.scrapling_net("https://a/", act=[{"do": "click", "target": "#a"}, {"do": "click", "target": "#b"},
                                               {"do": "click", "target": "#c"}])
    assert 失敗か(r) and r.種類 == "外部" and "段 1 で止めた" in r and "段 0:" in r
    assert [c[0] for c in 呼び] == ["open", "act", "act"]


def test_分からない段で止まる(monkeypatch):
    呼び = _偽(monkeypatch, ["〔送った: click #a〕〔確かめ: 分からない〕"])
    r = sf.scrapling_net("https://a/", act=[{"do": "click", "target": "#a"}, {"do": "click", "target": "#b"}])
    assert 失敗か(r) and r.種類 == "時間切れ"
    assert [c[0] for c in 呼び] == ["open", "act"]


def test_操作の後が壁なら失敗(monkeypatch):
    _偽(monkeypatch, ["〔送った: click #a〕〔確かめ: 変わった〕"], html="<html><title>Just a moment...</title><body>x</body></html>")
    r = sf.scrapling_net("https://a/", act=[{"do": "click", "target": "#a"}])
    assert 失敗か(r) and "壁のページ" in r and "段 0:" in r


def test_actはhttpの時だけ(monkeypatch):
    呼び = _偽(monkeypatch, [])
    r = sf.scrapling_net("https://a/", mode="stealth", act=[{"do": "click", "target": "#a"}])
    assert 失敗か(r) and r.種類 == "入力" and 呼び == []




def test_actが無ければブラウザに触らない(monkeypatch):
    呼び = _偽(monkeypatch, [])
    monkeypatch.setattr(sf, "_fetch", lambda *a: "status=200")
    assert sf.scrapling_net("https://a/").endswith("status=200") and 呼び == []


def test_HTMLはevalのresultから(monkeypatch):
    from scrapling_net import agent_browser as ab
    monkeypatch.setattr(ab, "_叩く", lambda *a, **k: {"success": True, "data": {"result": HTML}, "error": None})
    assert ab._ページのHTML() == HTML
    monkeypatch.setattr(ab, "_叩く", lambda *a, **k: {"success": True, "data": {"result": ""}, "error": None})
    assert 失敗か(ab._ページのHTML())






def _計画(node):
    return {"version": 1, "name": "t", "revision": "1", "nodes": [node], "outputs": {"x": {"$ref": node["id"] + "#"}}}


ACT = [{"do": "click", "target": "#a"}]










def test_変わらない段で止まり最後の段なら返す(monkeypatch):
    呼び = _偽(monkeypatch, ["〔送った: click #a〕〔確かめ: 変わらない〕"])
    r = sf.scrapling_net("https://a/", act=[{"do": "click", "target": "#a"}, {"do": "click", "target": "#b"}])
    assert 失敗か(r) and r.種類 == "外部" and [c[0] for c in 呼び] == ["open", "act"]
    _偽(monkeypatch, ["〔送った: click #a〕〔確かめ: 変わらない〕"])
    assert not 失敗か(sf.scrapling_net("https://a/", act=[{"do": "click", "target": "#a"}]))


def test_hoverは変わらなくても進む(monkeypatch):
    呼び = _偽(monkeypatch, ["〔送った: hover #a〕〔確かめ: 変わらない〕", "〔送った: click #b〕〔確かめ: 変わった〕"])
    r = sf.scrapling_net("https://a/", act=[{"do": "hover", "target": "#a"}, {"do": "click", "target": "#b"}])
    assert not 失敗か(r) and [c[0] for c in 呼び] == ["open", "act", "act", "html"]


def test_属性でパスワード欄と分かれば打たない(monkeypatch):
    呼び = _偽(monkeypatch, [])
    monkeypatch.setattr(sf._ab, "_パスワード欄か", lambda *a: True)
    r = sf.scrapling_net("https://a/", act=[{"do": "fill", "target": "#pin", "text": "x"}])
    assert 失敗か(r) and r.種類 == "入力" and [c[0] for c in 呼び] == ["open"]


def test_CAPTCHAのページは壁():
    assert sf._壁のページか("<title>Client Challenge</title>", "")
    assert sf._壁のページか("", "Unfortunately, bots use DuckDuckGo too.")
    assert not sf._壁のページか("<title>Search</title>", "results")


def test_waitの不備():
    assert "wait" in sf._操作の問題([{"do": "wait"}])
    assert sf._操作の問題([{"do": "wait", "target": "#a"}]) == ""
    assert sf._操作の問題([{"do": "wait", "text": "出た"}]) == ""


def test_出来事だけでも変わった():
    前 = {"url": "u", "title": "t", "tree": "- x"}
    assert sf._ab._判定(前, dict(前))[0] == "変わらない"
    札, 行 = sf._ab._判定(前, dict(前), ["送信: POST https://a/b"])
    assert 札 == "変わった" and 行 == ["送信: POST https://a/b"]


def test_送信の行は同じホストだけで中身を残さない():
    reqs = [{"url": "https://a.jp/login?token=s", "postData": "password=s"}, {"url": "https://ads.net/e"}]
    assert sf._ab._送信の行(reqs, "https://a.jp/") == ["送信: POST https://a.jp/login"]


@pytest.mark.parametrize("種, 答え, 動詞", [(None, "dismiss", "accept"), ("confirm", "dismiss", "dismiss"), ("confirm", "accept", "accept")])
def test_窓の閉じ方(monkeypatch, 種, 答え, 動詞):
    叩いた = []

    def 叩く(args, *a, **k):
        叩いた.append(args)
        return {"success": True, "data": {"type": 種, "message": "m"} if args[1] == "status" else {}}

    monkeypatch.setattr(sf._ab, "_叩く", 叩く)
    assert sf._ab._窓を閉じる({"data": {}}, 答え, False) == "" and 叩いた == []
    assert 動詞 in sf._ab._窓を閉じる({"data": {"dialogOpened": True}}, 答え, False)
    assert 叩いた[-1] == ["dialog", 動詞]


def test_frameの後に戻さない_ブラウザごと閉じるから(monkeypatch):
    _偽(monkeypatch, ["〔送った: frame #f〕〔確かめ: 変わらない〕", "〔送った: click #a〕〔確かめ: 変わった〕"])
    叩いた = []
    monkeypatch.setattr(sf._ab, "_叩く", lambda args, *a, **k: 叩いた.append(args) or {"success": True, "data": {}})
    r = sf.scrapling_net("https://a/", act=[{"do": "frame", "target": "#f"}, {"do": "click", "target": "#a"}])
    assert not 失敗か(r) and 叩いた == []


def test_開いた先が壁なら押さない(monkeypatch):
    呼び = _偽(monkeypatch, [])
    monkeypatch.setattr(sf, "_壁の前で待つ", lambda *a: "client challenge")
    r = sf.scrapling_net("https://a/", act=[{"do": "click", "target": "#a"}])
    assert 失敗か(r) and r.種類 == "外部" and "押さなかった" in r and [c[0] for c in 呼び] == ["open"]


class _時計:
    def __init__(self):
        self.今 = 0.0

    def monotonic(self):
        return self.今

    def sleep(self, s):
        self.今 += s


def test_壁が抜けるまで待つ(monkeypatch):
    列 = ["<title>Just a moment...</title>", HTML]
    叩いた = []
    monkeypatch.setattr(sf, "time", _時計())
    monkeypatch.setattr(sf._ab, "_ページのHTML", lambda *a: 列.pop(0))
    monkeypatch.setattr(sf._ab, "_叩く", lambda args, *a, **k: 叩いた.append(args) or {"success": True})
    assert sf._壁の前で待つ() == "" and 叩いた == [["wait", "--load", "load"]]


def test_壁が抜けなければ印を返す(monkeypatch):
    monkeypatch.setattr(sf, "time", _時計())
    monkeypatch.setattr(sf._ab, "_ページのHTML", lambda *a: "<title>Just a moment...</title>")
    assert sf._壁の前で待つ(3) == "just a moment..."


def test_フレームの中か():
    assert not sf._フレームの中か([{"do": "click", "target": "#a"}])
    assert sf._フレームの中か([{"do": "frame", "target": "#f"}, {"do": "click", "target": "#a"}])
    assert not sf._フレームの中か([{"do": "frame", "target": "#f"}, {"do": "frame", "target": "main"}])


def test_フレームのHTMLはget_htmlから(monkeypatch):
    ab = sf._ab
    monkeypatch.setattr(ab, "_叩く", lambda *a, **k: {"success": True, "data": {"html": "<body>x</body>"}})
    assert ab._フレームのHTML() == "<html><body>x</body></html>"
    monkeypatch.setattr(ab, "_叩く", lambda *a, **k: {"success": True, "data": {"html": ""}})
    assert 失敗か(ab._フレームのHTML())


def test_題が追いつくまで待つ(monkeypatch):
    ab = sf._ab
    前 = {"url": "a", "title": "a", "tree": "x"}
    途中 = {"url": "b", "title": "a", "tree": "x"}
    後 = {"url": "b", "title": "b", "tree": "x"}
    列 = [途中, 途中, 後, 後, 後, 後, 後, 後, 後]
    monkeypatch.setattr(ab, "time", _時計())
    monkeypatch.setattr(ab, "_観る", lambda *a: 列.pop(0))
    assert ab._落ち着くまで見る(前, 5, False) == 後


def test_変わらなければ期限まで見る(monkeypatch):
    ab = sf._ab
    前 = {"url": "a", "title": "a", "tree": "x"}
    時計 = _時計()
    monkeypatch.setattr(ab, "time", 時計)
    monkeypatch.setattr(ab, "_観る", lambda *a: dict(前))
    assert ab._落ち着くまで見る(前, 2, False) == 前 and 時計.今 >= 2


def test_届いた後に切れたら分からない():
    assert sf._ab._分からないか("Invalid response: EOF (the command reached the daemon but no reply)")


def test_操作の後も壁が抜けるのを待つ(monkeypatch):
    _偽(monkeypatch, ["〔送った: click #a〕〔確かめ: 変わった〕"])
    待った = []
    monkeypatch.setattr(sf, "_壁の前で待つ", lambda *a: 待った.append(1) or "")
    assert not 失敗か(sf.scrapling_net("https://a/", act=[{"do": "click", "target": "#a"}]))
    assert len(待った) == 2


def test_弱い印は本文が短い時だけ壁():
    s = '<script src="/cdn-cgi/challenge-platform/x.js"></script>'
    assert sf._壁のページか('<html><body>wait' + s + '</body></html>', '') == 'challenge-platform'
    assert sf._壁のページか('<html><body>' + 'あ' * 1000 + s + '</body></html>', '') == ''
