# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
import json

import pytest

from scrapling_net import agent_browser as ab
from scrapling_net.result import 失敗か

TREE = '''- heading "Login Page" [level=2, ref=e2]
- textbox "Username" [ref=e6]
- textbox "Password" [ref=e8]
- button " Login" [ref=e4]'''


def test_番号から役と名を拾う():
    assert ab._足場(TREE, "@e6") == {"role": "textbox", "name": "Username", "secret": False}
    assert ab._足場(TREE, "@e8")["secret"] is True
    assert ab._足場(TREE, "@e99") is None


def test_番号の段は役と名で探し直す命令になる():
    段 = {"no": 1, "do": "fill", "target": "@e6", "text": "tom", "locator": {"role": "textbox", "name": "Username"}}
    assert ab._段の命令(段) == ["find", "role", "textbox", "fill", "tom", "--name", "Username", "--exact"]


def test_秘密の段は値が無ければ叩く前に止まる():
    段 = {"no": 2, "do": "fill", "target": "@e8", "text": None, "secret": True,
          "locator": {"role": "textbox", "name": "Password"}}
    with pytest.raises(KeyError):
        ab._段の命令(段, {})
    assert ab._段の命令(段, {"2": "pw"})[4] == "pw"


def test_効いた操作だけ積み秘密は残さない():
    ab._今の手順[:] = [{"no": 0, "do": "open", "url": "u"}]
    前 = {"tree": TREE}
    ab._手順に積む("fill", "@e8", "pw", 前, "変わった")
    ab._手順に積む("click", "@e4", "", 前, "分からない")
    assert len(ab._今の手順) == 2
    assert ab._今の手順[1]["text"] is None and ab._今の手順[1]["secret"] is True


def test_再生で壊れた段は番号つきの失敗(monkeypatch, tmp_path):
    monkeypatch.setattr(ab, "_手順の棚", str(tmp_path))
    doc = {"name": "t", "end_url": "x", "steps": [{"no": 0, "do": "open", "url": "u"},
                                                   {"no": 1, "do": "click", "target": "#a", "text": ""}]}
    (tmp_path / "t.json").write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(ab, "_叩く", lambda *a, **k: {"success": False, "data": [
        {"command": ["open", "u"], "error": None}, {"command": ["click", "#a"], "error": "not found"}]})
    r = ab._再生("t", None, False)
    assert 失敗か(r) and "段 1 で壊れた" in r and "段 0〜0 は通った" in r


def test_全段通っても着いた所が違えば失敗(monkeypatch, tmp_path):
    monkeypatch.setattr(ab, "_手順の棚", str(tmp_path))
    doc = {"name": "t", "end_url": "https://a/secure", "steps": [{"no": 0, "do": "open", "url": "u"}]}
    (tmp_path / "t.json").write_text(json.dumps(doc), encoding="utf-8")

    def 叩く(args, *a, **k):
        if args[0] == "batch":
            return {"success": True, "data": [{"command": ["open", "u"], "error": None}]}
        if args[:2] == ["get", "url"]:
            return {"success": True, "data": {"url": "https://a/login"}}
        return {"success": True, "data": {}}
    monkeypatch.setattr(ab, "_叩く", 叩く)
    r = ab._再生("t", None, False)
    assert 失敗か(r) and "着いた所が違う" in r


def test_積んだ手順が無ければ保存しない():
    ab._今の手順.clear()
    assert 失敗か(ab._保存("x", "u"))
