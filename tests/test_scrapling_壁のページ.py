# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
from scrapling_net.fetch import _壁のページか


def test_cloudflareの待合室は壁():
    html = "<html><head><title>Just a moment...</title></head><body><div id='cf-challenge'></div></body></html>"
    assert _壁のページか(html, "Just a moment...") != ""


def test_本文だけのページは壁ではない():
    html = "<html><head><title>ある歌 歌詞</title></head><body><div id='kashi_area'>本文</div></body></html>"
    assert _壁のページか(html, "本文がここにある") == ""


def test_印が本文側にだけあっても拾う():
    assert _壁のページか("", "Enable JavaScript and cookies to continue") != ""
