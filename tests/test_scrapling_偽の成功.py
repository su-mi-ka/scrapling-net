# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
import sys
import types

import scrapling_net.fetch as sf
from scrapling_net.result import 失敗か

頼んだ = 'https://github.com/settings/profile'
ログイン = 'https://github.com/login?return_to=x'
パスワード = '<html><body><form><input type="password" name="p"></form></body></html>'
殻 = '<html><head><script src="a.js"></script><script>' + 'x' * 5000 + '</script></head><body><div id="app">Loading</div></body></html>'


class _Page:
    def __init__(self, url, html, text='本文', status=200):
        self.url, self.html_content, self._text, self.status = url, html, text, status

    def css(self, q):
        return []

    def get_all_text(self, ignore_tags=()):
        return self._text


def _偽(monkeypatch, http, browser=None):
    呼び = []

    class Fetcher:
        @staticmethod
        def get(*a, **k):
            return http

    class Dynamic:
        @staticmethod
        def fetch(*a, **k):
            呼び.append('browser')
            if isinstance(browser, Exception):
                raise browser
            return browser

    fake = types.ModuleType('scrapling.fetchers')
    fake.Fetcher, fake.StealthyFetcher, fake.DynamicFetcher = Fetcher, Fetcher, Dynamic
    monkeypatch.setitem(sys.modules, 'scrapling', types.ModuleType('scrapling'))
    monkeypatch.setitem(sys.modules, 'scrapling.fetchers', fake)
    return 呼び


def test_ログイン画面へ飛ばされたら分類する():
    assert sf._ログインへ飛ばされたか(頼んだ, ログイン, パスワード)


def test_ログイン画面を直に頼んだなら偽ではない():
    assert not sf._ログインへ飛ばされたか('https://github.com/login', 'https://github.com/login', パスワード)


def test_別の道へ飛んでも語が無くパスワード欄も無ければ偽ではない():
    assert not sf._ログインへ飛ばされたか('https://a.example/old', 'https://a.example/new', '<html><body>本文</body></html>')


def test_httpsやwwwや末尾の斜線の違いは飛ばされたに数えない():
    assert not sf._ログインへ飛ばされたか('http://a.example/x', 'https://www.a.example/x/', '<html><body>本文</body></html>')


def test_パスワード欄が無くても認証の道へ飛ばされたら分類する():
    assert sf._ログインへ飛ばされたか('https://a.example/x', 'https://sso.example/signin?next=x', '<html><body>メール</body></html>')


def test_着いた先が読めない時は分類しない():
    assert not sf._ログインへ飛ばされたか(頼んだ, '', パスワード)


def test_殻のページを分類する():
    assert sf._JSの殻か(殻)


def test_短いが素のページは殻ではない():
    assert not sf._JSの殻か('<html><head><title>t</title></head><body><p>' + 'あ' * 145 + '</p></body></html>')


def test_本文の多いページは殻ではない():
    assert not sf._JSの殻か('<html><head><script>' + 'x' * 50000 + '</script></head><body>' + 'あ' * 1000 + '</body></html>')


def test_ログインへ飛ばされたら失敗の型で返す(monkeypatch):
    呼び = _偽(monkeypatch, _Page(ログイン, パスワード))
    r = sf._fetch(頼んだ, 'http', None, 10)
    assert 失敗か(r) and r.種類 == '外部' and 'ログイン画面へ飛ばされた' in r and ログイン in r and 呼び == []


def test_ログインへ飛ばされたら梯子を登らず道の成否に数えない(monkeypatch):
    r = sf._分類つき失敗('scrapling_net 失敗: ログイン画面へ飛ばされた', '外部', sf.分_ログイン)
    呼び = []
    monkeypatch.setattr(sf, '_一段', lambda url, mode, css, t: 呼び.append(mode) or r)
    monkeypatch.setattr(sf, '_段の順', lambda url: ['http', 'stealth'])
    assert 失敗か(sf._梯子(頼んだ, '', 10))
    assert 呼び == ['http']
    assert sf._成否の札('http', r) == []


def test_殻なら描画後の本文を返す(monkeypatch):
    u = 'https://a.example/js'
    _偽(monkeypatch, _Page(u, 殻, 'Loading'), _Page(u, '<html><body>' + 'あ' * 500 + '</body></html>', 'あ' * 500))
    r = sf._fetch(u, 'http', None, 10)
    assert not 失敗か(r)
    assert '本文の分類: httpで見えていない' in r and 'mode=browser' in r and 'あああ' in r


def test_描画しても薄ければhttpの結果に札を付ける(monkeypatch):
    u = 'https://a.example/js'
    _偽(monkeypatch, _Page(u, 殻, 'Loading'), _Page(u, 殻, 'Loading'))
    r = sf._fetch(u, 'http', None, 10)
    assert not 失敗か(r) and '本文の分類: 描画後も薄い' in r and 'mode=http' in r


def test_確かめが落ちたら確かめられなかったと書く(monkeypatch):
    u = 'https://a.example/js'
    _偽(monkeypatch, _Page(u, 殻, 'Loading'), RuntimeError('起動できない'))
    r = sf._fetch(u, 'http', None, 10)
    assert not 失敗か(r) and '本文の分類: 確かめられなかった' in r and '起動できない' in r


def test_素のページではブラウザを立てない(monkeypatch):
    u = 'https://a.example/'
    呼び = _偽(monkeypatch, _Page(u, '<html><body><p>' + 'あ' * 145 + '</p></body></html>', 'あ' * 145))
    assert not 失敗か(sf._fetch(u, 'http', None, 10)) and 呼び == []


def test_見えていなかった本文はhttpの失敗とbrowserの成功に数える():
    札 = sf._成否の札('http', sf.取得('本文の分類: httpで見えていない（http=7字・browser=500字）\nstatus=200 mode=browser', sf.分_見えていない))
    assert [(d, ok) for d, ok, _ in 札] == [('http', False), ('browser', True)]


def test_描画後も薄い本文は道の成否に数えない():
    assert sf._成否の札('http', sf.取得('status=200 mode=http\n本文の分類: 描画後も薄い', sf.分_薄い)) == []


def test_見えていなかった本文は梯子の札がbrowserになる(monkeypatch):
    r = sf.取得('本文の分類: httpで見えていない（http=7字・browser=500字）\nstatus=200 mode=browser', sf.分_見えていない)
    monkeypatch.setattr(sf, '_一段', lambda *a: r)
    monkeypatch.setattr(sf, '_段の順', lambda url: ['http', 'stealth'])
    assert 'browser✓' in sf._梯子('https://a.example/js', '', 10)


素 = '<html><body>記事</body></html>'
長い記事 = '<html><body><form><input type="password"></form>' + 'あ' * 3000 + '</body></html>'


def test_認証の語を含むだけの記事へ飛んでも偽ではない():
    for 先 in ('blog/how-to-login-safely', 'docs/auth-guide', 'docs/oauth/overview'):
        assert not sf._ログインへ飛ばされたか('https://a.example/p/1', 'https://a.example/' + 先, 素), 先


def test_ログイン欄が付いた長い記事へ飛んでも偽ではない():
    assert not sf._ログインへ飛ばされたか('https://a.example/old', 'https://a.example/new', 長い記事)


def test_認証の道の段や頭のホストは分類する():
    for 先 in ('https://a.example/users/sign_in', 'https://a.example/login.php', 'https://auth.example/start'):
        assert sf._ログインへ飛ばされたか('https://a.example/x', 先, 素), 先


def test_戻り先に頼んだ道があれば分類する():
    着 = 'https://x.com/i/jf/onboarding/web?redirect_after_login=%2Fsettings%2Faccount&mode=login'
    assert sf._ログインへ飛ばされたか('https://x.com/settings/account', 着, 素)


def test_戻り先でない欄に道があっても偽ではない():
    assert not sf._ログインへ飛ばされたか('https://a.example/old', 'https://a.example/new?from=/old', 素)


def test_飛ばずにログインを求めるページを分類する():
    u = 'https://news.ycombinator.com/submit'
    assert sf._ログインへ飛ばされたか(u, u, パスワード)


def test_飛ばず本文が長ければ偽ではない():
    u = 'https://a.example/article'
    assert not sf._ログインへ飛ばされたか(u, u, 長い記事)


def test_登録の画面を直に頼んだなら偽ではない():
    u = 'https://a.example/signup'
    assert not sf._ログインへ飛ばされたか(u, u, パスワード)


def test_飛ばずに求められた時の失敗の文(monkeypatch):
    u = 'https://a.example/submit'
    _偽(monkeypatch, _Page(u, パスワード))
    r = sf._fetch(u, 'http', None, 10)
    assert 失敗か(r) and r.種類 == '外部' and 'ログイン画面が返った' in r
    assert sf._成否の札('http', r) == []
