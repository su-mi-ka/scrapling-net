# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
from __future__ import annotations

import json
import os

import pytest

from scrapling_net import detour as 迂回路


@pytest.fixture(autouse=True)
def _仮の蔵(tmp_path, monkeypatch):
    """蔵をテスト用の置き場へ。本物の fio/data には触れない。"""
    monkeypatch.setenv("SCRAPLING_NET_DETOUR_STORE", str(tmp_path / "detours.json"))
    迂回路.忘れる()
    yield
    迂回路.忘れる()


# 1. 未知の道たち → 渡された順のまま（学習前は焼き込みの順が生きる）
def test_学習前は渡された順のまま():
    assert 迂回路.並べる(["a", "b", "c"]) == ["a", "b", "c"]


# 2. 通った道が前へ・弾かれた道が後ろへ（育つ）
def test_通った道が前へ育つ():
    for _ in range(3):
        迂回路.覚える("engine:duckduckgo", False, "blocked")
    for _ in range(3):
        迂回路.覚える("engine:bing", True)
    順 = 迂回路.並べる(["engine:duckduckgo", "engine:bing", "engine:duckduckgo_html"])
    assert 順[0] == "engine:bing"
    assert 順[-1] == "engine:duckduckgo"


# 3. 道は消えない（集合不変・飢えさせない）
def test_道は消えない():
    for _ in range(10):
        迂回路.覚える("x", False, "always blocked")
    順 = 迂回路.並べる(["x", "y"])
    assert sorted(順) == ["x", "y"]


# 4. 明示の先頭は学習に勝つ
def test_明示の先頭は学習に勝つ():
    for _ in range(5):
        迂回路.覚える("a", False)
    for _ in range(5):
        迂回路.覚える("b", True)
    assert 迂回路.並べる(["a", "b"], 先頭="a")[0] == "a"


# 5. 退路 SCRAPLING_NET_DETOUR_LEARN=0 → 覚えない・並べ替えない
def test_退路で一行も効かない(monkeypatch):
    monkeypatch.setenv("SCRAPLING_NET_DETOUR_LEARN", "0")
    迂回路.覚える("a", False)
    迂回路.覚える("b", True)
    assert 迂回路.並べる(["a", "b"]) == ["a", "b"]
    assert 迂回路.見立て()["成績"] == {}


# 6. 蔵が壊れていても例外を出さず、渡された順のまま
def test_壊れた蔵でも落ちない(tmp_path, monkeypatch):
    蔵 = tmp_path / "broken.json"
    蔵.write_text("{ これはJSONではない", encoding="utf-8")
    monkeypatch.setenv("SCRAPLING_NET_DETOUR_STORE", str(蔵))
    迂回路.忘れる()
    assert 迂回路.並べる(["a", "b"]) == ["a", "b"]
    迂回路.覚える("a", True)          # 壊れた蔵の上からでも書き直せる
    assert 迂回路.見立て()["成績"]["a"]["通"] == 1


# 7. 蔵は再読込を跨いで残る（プロセスが替わっても育ちが消えない）
def test_蔵は再読込を跨いで残る(tmp_path, monkeypatch):
    蔵 = tmp_path / "persist.json"
    monkeypatch.setenv("SCRAPLING_NET_DETOUR_STORE", str(蔵))
    迂回路.忘れる()
    迂回路.覚える("mine_firefox", True)
    迂回路.忘れる()                    # プロセス再起動の代わり
    順 = 迂回路.並べる(["tor", "mine_firefox"])
    assert 順[0] == "mine_firefox"
    d = json.loads(蔵.read_text(encoding="utf-8"))
    assert d["成績"]["mine_firefox"]["通"] == 1




