# -*- coding: utf-8 -*-
"""ページの取得と、取得前の操作を一度に行う道具。"""
from scrapling_net.result import 失敗 as _道具の失敗
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from scrapling_net import agent_browser as _ab
from scrapling_net.result import 失敗か

分_取れた = '取れた'
分_見えていない = 'httpで見えていない'
分_描画後も無い = '描画後も無い'
分_0件不明 = '0件を確かめられなかった'
分_薄い = '描画後も薄い'
分_本文不明 = '本文を確かめられなかった'
分_比べていない = '比べていない0件'
分_無いページ = '無いページ'
分_ログイン = 'ログイン画面'
分_壁 = '壁'
分_空 = '空の本文'
分_断られた = '断られた'
分_操作不明 = '操作が効いたか不明'
分_操作後ログイン = '操作後のログイン画面'
分_状態不明 = 'ステータス不明'
分_切り詰め = '切り詰めた'
分_検索0件 = '検索0件'
分_見えて切り詰め = 'httpで見えず描画後は切り詰めた'
分_最後変わらず = '最後の段が変わらない'


class 取得(str):
    # 成功の返り。str としては本文のまま、分類の欄で意味を運ぶ。失敗は 失敗 の型に同じ欄を足す。
    分類: str

    def __new__(cls, 本文: object = '', 分類: str = 分_取れた) -> '取得':
        self = super().__new__(cls, str(本文))
        self.分類 = 分類
        return self


def _分類つき失敗(本文, 種類: str, 分類: str):
    出 = _道具の失敗(本文, 種類=種類)
    出.分類 = 分類
    return 出


def _分類(r) -> str:
    # reload で型が作り直されても読めるよう、isinstance を使わない
    return getattr(r, '分類', '')


_壁の印 = (
    "just a moment...", "checking your browser", "cf-challenge",
    "cf_chl_opt", "attention required! | cloudflare", "enable javascript and cookies to continue",
    "ddos protection by cloudflare", "verifying you are human", "please verify you are a human",
    "client challenge", "enter the characters seen in the image", "bots use duckduckgo too",
)


_弱い印 = "challenge-platform"
_壁の本文の上限 = 400


def _本文の字数(html: str) -> int:
    import re
    t = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", html or "", flags=re.S | re.I)
    return len("".join(re.sub(r"<[^>]+>", " ", t).split()))


def _壁のページか(html: str, text: str) -> str:
    """待合室・チャレンジのページなら当たった印を返す。違えば空文字。"""
    hay = ((html or "")[:20000] + chr(10) + (text or "")[:4000]).lower()
    for m in _壁の印:
        if m in hay:
            return m
    if _弱い印 in hay and _本文の字数(html) < _壁の本文の上限:
        return _弱い印
    return ""


def _ステータスの値(値):
    # 純粋関数。読めた数だけをステータスにする。
    return 値 if type(値) is int and 100 <= 値 <= 599 else "?"


class _生のページ:
    """nodriver / Byparr が返した HTML を、scrapling の page と同じ口（status・css・get_all_text・html_content）で包む。"""

    def __init__(self, status, html: str):
        from scrapling.parser import Selector

        self.status = _ステータスの値(status)
        self.html_content = html or ""
        self._sel = Selector(self.html_content or "<html></html>")

    def css(self, q):
        return self._sel.css(q)

    def get_all_text(self, *a, **k):
        return self._sel.get_all_text(*a, **k)


def _ループを畳む(loop) -> None:
    # 残ったタスクを済ませてから閉じる。b.stop() は aclose を積むだけで、走らせる loop が要る。
    import asyncio

    try:
        残り = asyncio.all_tasks(loop)
        if 残り:
            loop.run_until_complete(asyncio.wait(残り, timeout=1))
        残り = [x for x in asyncio.all_tasks(loop) if not x.done()]
        for x in 残り:
            x.cancel()
        if 残り:
            loop.run_until_complete(asyncio.gather(*残り, return_exceptions=True))
        loop.run_until_complete(loop.shutdown_asyncgens())
    except Exception:
        logging.getLogger(__name__).debug("loop を畳めない", exc_info=True)
    finally:
        loop.close()


async def _nodriverのステータス(tab):
    try:
        return await tab.evaluate(_ab._ステータスの式)
    except Exception:
        return "?"


def _nodriver_page(url: str, timeout_s: int):
    """実機の Chrome を CDP で直に動かす（webdriver の痕跡が無い）。JS の待合室は数秒待てば抜けることがある。"""
    import asyncio
    import nodriver as uc

    async def go():
        b = await uc.start(headless=True)
        try:
            tab = await b.get(url)
            await tab.sleep(min(12, max(4, timeout_s // 6)))
            return await tab.get_content(), await _nodriverのステータス(tab)
        finally:
            try:
                b.stop()
            except Exception:
                pass

    loop = asyncio.new_event_loop()
    try:
        html, status = loop.run_until_complete(go())
    finally:
        _ループを畳む(loop)
    err = _chromeのエラーページか(html)
    if err:
        raise ConnectionError(f"Chrome が自前のエラーページを出した（{err}）＝相手から何も取れていない")
    return _生のページ(status, html)


def _chromeのエラーページか(html: str) -> str:
    import re
    h = (html or "")[:60000]
    if 'id="main-frame-error"' not in h and "neterror" not in h and "chrome-error://" not in h:
        return ""
    m = re.search(r"\b(?:net::)?(ERR_[A-Z_]+)\b", h)
    return m.group(1) if m else "neterror"


def _byparr_口() -> str:
    import os

    return (os.environ.get("SCRAPLING_NET_BYPARR_URL") or "http://127.0.0.1:8191").rstrip("/")


def _byparr_page(url: str, timeout_s: int):
    """WSL の docker に立てた Byparr（FlareSolverr 互換）へ渡す。立っていなければ例外＝その段は失敗。"""
    import json
    import urllib.request

    body = json.dumps({"cmd": "request.get", "url": url, "maxTimeout": int(timeout_s) * 1000}).encode()
    req = urllib.request.Request(_byparr_口() + "/v1", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout_s + 10) as r:
        d = json.loads(r.read().decode("utf-8", "replace"))
    sol = d.get("solution") or {}
    if d.get("status") != "ok" or not sol:
        raise RuntimeError(f"Byparr が解けなかった: {d.get('status')} {str(d.get('message'))[:200]}")
    return _生のページ(sol.get("status", "?"), sol.get("response") or "")


def _fetch(url: str, mode: str, css, timeout_s: int) -> str:
    from scrapling.fetchers import Fetcher, StealthyFetcher, DynamicFetcher

    if mode == "stealth":
        page = StealthyFetcher.fetch(url, headless=True, solve_cloudflare=True)
    elif mode == "browser":
        # 梯子が先に browser を選ぶのは描画を待って取れたホスト。同じ待ち方で取る
        if css:
            _待ち切れの行を黙らせる()
            page = DynamicFetcher.fetch(url, wait_selector=css, timeout=_描画の待ちms)
        else:
            page = DynamicFetcher.fetch(url)
    elif mode == "nodriver":
        page = _nodriver_page(url, timeout_s)
    elif mode == "byparr":
        page = _byparr_page(url, timeout_s)
    else:
        page = Fetcher.get(url, impersonate="chrome", stealthy_headers=True)
    結果 = _ページを返す(page, url, mode, css)
    if 失敗か(結果):
        return 結果
    飛んだ = _飛ばされた失敗(url, page)
    if 飛んだ:
        return 飛んだ
    if mode == 'http' and css and len(page.css(css)) == 0:
        return _0件を見比べる(結果, url, css)
    if mode == 'http' and not css and _JSの殻か(_ページのHTML(page)):
        return _本文を見比べる(結果, url, _ページのHTML(page))
    return 結果


class _待ち切れの行を落とす(logging.Filter):
    def filter(self, record):
        return not record.getMessage().startswith("Error waiting for selector")


def _待ち切れの行を黙らせる() -> None:
    log = logging.getLogger("scrapling")
    if not any(type(f).__name__ == "_待ち切れの行を落とす" for f in log.filters):
        log.addFilter(_待ち切れの行を落とす())


_描画の待ちms = 8000


def _0件を見比べる(http結果: str, url: str, css: str) -> str:
    from scrapling.fetchers import DynamicFetcher

    _待ち切れの行を黙らせる()
    try:
        page = DynamicFetcher.fetch(url, wait_selector=css, timeout=_描画の待ちms)
        描画 = _ページを返す(page, url, "browser", css)
        件数 = len(page.css(css))
    except Exception as e:
        return 取得(http結果 + chr(10) + f"0件の分類: 確かめられなかった（{type(e).__name__}: {str(e)[:200]}）", 分_0件不明)
    if 失敗か(描画):
        return 取得(http結果 + chr(10) + f"0件の分類: 確かめられなかった（{str(描画).splitlines()[0][:200]}）", 分_0件不明)
    if 件数 == 0:
        return 取得(http結果 + chr(10) + f"0件の分類: 描画後も無い（http=0件・browser=0件・{_描画の待ちms // 1000}秒待った）。不在の証明にはならない（ログインの要るページ・押さないと出ない要素・もっと遅い要素もこう出る）", 分_描画後も無い)
    return 取得(f"0件の分類: httpで見えていない（http=0件・browser={件数}件）" + chr(10) + 描画, _描画の分類(描画))


_認証の語 = frozenset(('login', 'log-in', 'log_in', 'signin', 'sign-in', 'sign_in', 'logon', 'wp-login', 'sso', 'saml', 'authorize'))
_認証のホスト = frozenset(('login', 'auth', 'sso', 'signin', 'accounts'))
_登録の語 = frozenset(('signup', 'sign-up', 'sign_up', 'register', 'join', 'password', 'reset'))
_戻り先の欄 = frozenset(('return_to', 'returnto', 'return_url', 'returnurl', 'redirect', 'redirect_to', 'redirect_uri', 'redirect_after_login', 'next', 'continue', 'callback'))
# 実測: github.com/login の本文は 519 字。長い本文にログイン欄が付いただけのページは分類しない。
_認証画面の本文の上限 = 1500
_パスワード欄 = r'<input[^>]+type *= *.?password'
# 実測: quotes.toscrape.com/js/ は HTML 5706 字に本文 75 字、example.com は 573 字に 145 字。
_殻の本文の上限 = 200
_殻のHTMLの下限 = 2000
_本文の描画ms = 20000


def _場所の鍵(url: str) -> tuple:
    from urllib.parse import urlsplit

    u = urlsplit(url)
    return (u.hostname or '').lower().removeprefix('www.'), u.path.rstrip('/')


def _道の段(url: str) -> list:
    # 語の一部ではなく段全体で見る（/blog/how-to-login-safely を拾わない）。拡張子は外す。
    return [段.lower().split('.')[0] for 段 in _場所の鍵(url)[1].split('/') if 段]


def _認証の道か(url: str) -> bool:
    return _場所の鍵(url)[0].split('.')[0] in _認証のホスト or any(段 in _認証の語 for 段 in _道の段(url))


def _戻り先を持つか(頼んだ: str, 着いた: str) -> bool:
    from urllib.parse import parse_qsl, urlsplit

    道 = _場所の鍵(頼んだ)[1]
    if not 道:
        return False
    return any(k.lower() in _戻り先の欄 and 道 in v for k, v in parse_qsl(urlsplit(着いた).query))


def _認証を直に頼んだか(url: str) -> bool:
    return _認証の道か(url) or any(段 in _登録の語 for 段 in _道の段(url))


def _ログインへ飛ばされたか(頼んだ: str, 着いた: str, html: str) -> bool:
    # 純粋関数。認証や登録の画面を直に頼んだ時と、着いた先が読めない時は分類しない。
    import re

    if not 着いた:
        return False
    try:
        if _認証を直に頼んだか(頼んだ):
            return False
        入口だけ = bool(re.search(_パスワード欄, html or '', re.I)) and _本文の字数(html) < _認証画面の本文の上限
        if _場所の鍵(頼んだ) == _場所の鍵(着いた):
            return 入口だけ
        return _認証の道か(着いた) or _戻り先を持つか(頼んだ, 着いた) or 入口だけ
    except ValueError:
        return False


def _JSの殻か(html: str) -> bool:
    # 純粋関数。HTML は大きいのに本文がほとんど無く、script を持つページ。
    h = html or ''
    return len(h) >= _殻のHTMLの下限 and '<script' in h.lower() and _本文の字数(h) < _殻の本文の上限


def _ページのHTML(page) -> str:
    try:
        h = getattr(page, 'html_content', '') or ''
    except Exception:
        return ''
    return h if isinstance(h, str) else ''


def _飛ばされた失敗(url: str, page):
    着いた = str(getattr(page, 'url', '') or '')
    if not _ログインへ飛ばされたか(url, 着いた, _ページのHTML(page)):
        return None
    if _場所の鍵(url) == _場所の鍵(着いた):
        return _分類つき失敗(f'scrapling_net 失敗: ログイン画面が返った（頼んだ {url}）。頼んだページの中身は取れていない', '外部', 分_ログイン)
    return _分類つき失敗(f'scrapling_net 失敗: ログイン画面へ飛ばされた（頼んだ {url} → 着いた {着いた}）。頼んだページの中身は取れていない', '外部', 分_ログイン)


def _本文を見比べる(http結果: str, url: str, html: str) -> str:
    from scrapling.fetchers import DynamicFetcher

    前 = _本文の字数(html)
    try:
        page = DynamicFetcher.fetch(url, network_idle=True, timeout=_本文の描画ms)
        描画 = _ページを返す(page, url, 'browser', None)
    except Exception as e:
        return 取得(http結果 + chr(10) + f'本文の分類: 確かめられなかった（{type(e).__name__}: {str(e)[:200]}）', 分_本文不明)
    if 失敗か(描画):
        return 取得(http結果 + chr(10) + f'本文の分類: 確かめられなかった（{str(描画).splitlines()[0][:200]}）', 分_本文不明)
    飛んだ = _飛ばされた失敗(url, page)
    if 飛んだ:
        return 飛んだ
    後 = _本文の字数(_ページのHTML(page))
    if 後 <= 前 or 後 < _殻の本文の上限:
        return 取得(http結果 + chr(10) + f'本文の分類: 描画後も薄い（http={前}字・browser={後}字）。中身が無いとは限らない（押さないと出ない・もっと遅い物もこう出る）', 分_薄い)
    return 取得(f'本文の分類: httpで見えていない（http={前}字・browser={後}字）' + chr(10) + 描画, _描画の分類(描画))


# 2026-11-05 ご主人様「ネットの方は修正して」: 検索の0件を、取れたページとして成功と言わない。
_検索の名 = frozenset(('google', 'bing', 'duckduckgo', 'yahoo'))


def _検索0件か(url: str, text: str) -> bool:
    # 純粋関数。検索サイトの頭に0件の印がある時だけ真。処理できない旨の文言は普通の結果にも出たので見ない。
    import re
    from urllib.parse import urlsplit

    try:
        名 = set((urlsplit(url).hostname or '').lower().split('.'))
    except ValueError:
        return False
    if not 名 & _検索の名:
        return False
    頭 = (text or '')[:2000]
    return bool(re.search('約[ 　]*0[ 　]*件', 頭)) or '一致する情報は見つかりませんでした' in 頭


def _描画の分類(描画) -> str:
    分類 = _分類(描画)
    if 分類 == 分_切り詰め:
        return 分_見えて切り詰め
    return 分_検索0件 if 分類 == 分_検索0件 else 分_見えていない


def _ページを返す(page, url: str, mode: str, css) -> str:
    out = [f"status={getattr(page, 'status', '?')} mode={mode} url={url}"]
    if css:
        hits = page.css(css)
        out.append(f"css='{css}' hit={len(hits)}件")
        shown = list(hits)[:40]
        切った = len(hits) > len(shown)
        if 切った:
            out.append(f'…({len(hits)}件中{len(shown)}件だけ返す)')
        cap = max(300, 8000 // max(1, len(shown)))
        for h in shown:
            try:
                t = h.get_all_text(strip=True)
            except Exception:
                t = str(h)
            切った = 切った or len(t) > cap
            out.append(f"- {t[:cap]}" + (f" …({len(t)}字中{cap}字で切り詰め)" if len(t) > cap else ""))
    else:
        try:
            text = page.get_all_text(ignore_tags=("script", "style"))
        except TypeError:
            text = page.get_all_text()
        text = "\n".join(l.strip() for l in text.splitlines() if l.strip())
        切った = len(text) > 8000
        out.append(text[:8000] + ("\n…(8000字で切り詰め)" if len(text) > 8000 else ""))
    status = getattr(page, "status", None)
    if isinstance(status, int) and status >= 400:
        return _分類つき失敗(f"scrapling_net 失敗: 相手が {status} を返した\n" + "\n".join(out)[:1500], "外部", 分_無いページ if status in (404, 410) else 分_断られた)
    try:
        html = getattr(page, "html_content", "") or ""
    except Exception:
        html = ""
    印 = _壁のページか(html if isinstance(html, str) else "", chr(10).join(out[1:]))
    if 印:
        return _分類つき失敗(f"scrapling_net 失敗: 相手は {status} を返したが、中身は壁のページだった（印『{印}』）"
                          + ("。操作の続きは人の手番（押し直さない）" if mode == "act" else "。mode='stealth' で読み直せる") + chr(10) + out[0], "外部", 分_壁)
    if not css and not text:
        return _分類つき失敗(f"scrapling_net 失敗: 相手は {status} を返したが本文が空だった"
                          "（JS で描くページか、中身を返していない。mode='browser' で読み直せる）\n" + out[0], "外部", 分_空)
    return 取得("\n".join(out), 分_比べていない if css and len(hits) == 0 else 分_検索0件 if not css and _検索0件か(url, text) else 分_状態不明 if status == "?" else 分_切り詰め if 切った else 分_取れた)


def scrapling_net(url: str, mode: str = "http", css: str = "", timeout_s: int = 90, act: list | None = None) -> str:
    return _札を付ける(_取る(url, mode, css, timeout_s, act), act, url)


_札の表 = {
    分_切り詰め: ('未確認', '切り詰めて返した。続きは読んでいない'),
    分_検索0件: ('未確認', '検索は0件と出た。不在の証明にはならない'),
    分_見えて切り詰め: ('未確認', 'http では見えず、描画すると取れたが、切り詰めて返した'),
    分_見えていない: ('成功', 'http では見えず、描画すると取れた'),
    分_描画後も無い: ('未確認', '要素は見つからなかったが、不在の証明にはならない'),
    分_0件不明: ('未確認', '要素は0件で、描画して確かめることもできなかった'),
    分_薄い: ('未確認', 'ページは返ったが本文が薄く、頼んだ中身か分からない'),
    分_本文不明: ('未確認', '本文が薄く、描画して確かめることもできなかった'),
    分_比べていない: ('未確認', '要素は0件で、描画との比較はしていない。不在の証明にはならない'),
    分_操作後ログイン: ('未確認', '操作の後にログイン画面へ着いた。ログインを押した結果か、求められたのか分からない'),
    分_状態不明: ('未確認', 'ページは返ったがステータスが読めず、エラーのページか分からない'),
    分_最後変わらず: ('未確認', '最後の操作で画面は変わらなかった。効いたか分からない'),
}


def _状態と意味(r, act, url: str = '') -> tuple:
    # 純粋関数。返りの分類の欄を (状態, 意味) にする。本文は読まない（失敗の理由の一行を除く）。
    分類 = _分類(r)
    if 失敗か(r):
        理由 = (str(r).splitlines() or [''])[0].replace('scrapling_net 失敗: ', '').replace('scrapling_net: ', '')[:300]
        if 分類 == 分_操作不明 or (act and r.種類 == '時間切れ'):
            return '未確認', f'操作が効いたか分からない。押し直す前に相手の側を確かめる。{理由}'
        return '失敗', f'頼んだ物は取れていない。{理由}'
    if 分類 in _札の表:
        return _札の表[分類]
    if act:
        return '成功', '操作を終えてページを取れた。狙いどおりの結果かは見ていない'
    try:
        直 = _認証を直に頼んだか(url)
    except ValueError:
        直 = False
    if 直:
        return '成功', '頼まれた認証の画面を取れた。ログイン画面の判定は掛けていない'
    return '成功', 'ページを取れた。壁・ログイン画面・空の本文の印は機械の判定で出なかった'


def _札を付ける(r, act, url: str = ''):
    状態, 意味 = _状態と意味(r, act, url)
    札 = f'状態: {状態}（{意味}）' + chr(10) + str(r)
    if not 失敗か(r):
        return 取得(札, _分類(r) or 分_取れた)
    出 = _分類つき失敗(札, r.種類, _分類(r))
    出.例外型 = getattr(r, '例外型', '')
    return 出


def _取る(url: str, mode: str, css: str, timeout_s: int, act) -> str:
    if act:
        if mode != "http":
            return _道具の失敗("scrapling_net: act は mode='http' の時だけ使える（壁を越えた状態は Chrome へ渡せない）", 種類="入力")
        # 2026-11-05: 同時の act がページを奪い合わないよう一回ごとに分ける（frame の中に居ても閉じれば消える）
        with _ab.使い捨てのセッション():
            return _操作して取る(url, act, css)
    if mode == "auto":
        return _梯子(url, css, timeout_s)
    r = _一段(url, mode, css, timeout_s)
    _覚える(url, mode, r)
    return r


_変わらなくてよい = ("hover", "scroll", "wait", "frame")


def _操作の問題(act) -> str:
    """純粋関数。ブラウザに触る前に分かる不備を返す。無ければ空文字。"""
    if not isinstance(act, list):
        return "act は配列で渡す"
    for i, 段 in enumerate(act):
        if not isinstance(段, dict) or 段.get("do") not in _ab._ACT:
            return f"段 {i}: do は {'/'.join(_ab._ACT)} のどれか"
        do, target, text = 段["do"], 段.get("target") or "", 段.get("text") or ""
        if target.startswith("@"):
            return f"段 {i}: @eN は開き直すと別の要素を指しうる。CSS で渡すか agent_browser で進める"
        if any(k in target.lower() for k in ("password", "passwd")):
            return f"段 {i}: パスワード欄は act で扱わない（引数が記録に残る）。agent_browser の replay(secrets) で渡す"
        if do in ("fill", "type", "select") and not text:
            return f"段 {i}: {do} には text が要る"
        if do == "press" and not (text or target):
            return f"段 {i}: press にはキーが要る"
        if do == "wait" and not (target or text):
            return f"段 {i}: wait には target か text が要る"
        if do not in ("press", "scroll", "wait") and not target:
            return f"段 {i}: {do} には target が要る"
    return ""


def _フレームの中か(act: list) -> bool:
    """純粋関数。最後の frame の段が main 以外なら中に居る。"""
    入り = [段.get("target") for 段 in act if 段.get("do") == "frame"]
    return bool(入り) and 入り[-1] != "main"


def _壁の前で待つ(秒: float = 8.0) -> str:
    """開いた先が待合室なら抜けるまで待つ。抜けなければ印を返す（待合室を押さない）。"""
    期限 = time.monotonic() + 秒
    見た = False
    while True:
        html = _ab._ページのHTML()
        印 = "" if 失敗か(html) else _壁のページか(html, "")
        if not 印:
            if 見た:
                _ab._叩く(["wait", "--load", "load"], 15)
            return ""
        if time.monotonic() >= 期限:
            return 印
        見た = True
        time.sleep(1)


def _操作して取る(url: str, act: list, css: str) -> str:
    問題 = _操作の問題(act)
    if 問題:
        return _道具の失敗(f"scrapling_net: {問題}", 種類="入力")
    try:
        開いた = _ab.agent_browser("open", url=url)
        if 失敗か(開いた):
            return 開いた
        壁 = _壁の前で待つ()
        if 壁:
            return _分類つき失敗(f"scrapling_net: 開いた先が壁のページのまま（印『{壁}』）なので押さなかった。続きは人の手番", "外部", 分_壁)
        跡 = []
        for i, 段 in enumerate(act):
            if 段["do"] in ("fill", "type") and _ab._パスワード欄か(段.get("target") or ""):
                return _道具の失敗(chr(10).join([f"scrapling_net: 段 {i} はパスワード欄（引数が記録に残る）。agent_browser の replay(secrets) で渡す", *跡]), 種類="入力")
            r = _ab.agent_browser("act", do=段["do"], target=段.get("target") or "", text=段.get("text") or "",
                                  dialog=段.get("dialog") or "dismiss")
            if 失敗か(r):
                return _道具の失敗(chr(10).join([f"scrapling_net: 段 {i} で止めた", *跡, str(r)]), 種類=r.種類)
            頭 = str(r).splitlines()[0]
            跡.append(f"段 {i}: {頭}")
            if "〔確かめ: 分からない〕" in 頭:
                return _分類つき失敗(chr(10).join([f"scrapling_net: 段 {i} の結果が分からないので止めた（このブラウザは閉じた。押し直す前に相手の側を確かめる）", *跡]), "時間切れ", 分_操作不明)
            if "〔確かめ: 変わらない〕" in 頭 and 段["do"] not in _変わらなくてよい and i < len(act) - 1:
                return _分類つき失敗(chr(10).join([f"scrapling_net: 段 {i} で何も変わらなかったので次へ進まなかった", *跡]), "外部", 分_操作不明)
        if not _フレームの中か(act):
            _壁の前で待つ()
        html = _ab._フレームのHTML() if _フレームの中か(act) else _ab._ページのHTML()
        if 失敗か(html):
            return _道具の失敗(chr(10).join(["scrapling_net: 操作の後のページが取れなかった", *跡, str(html)]), 種類=html.種類)
        着いた = _ab._今のURL() or url
        status = "?" if _フレームの中か(act) else _ab._今のステータス()
        結果 = _ページを返す(_生のページ(status, html), 着いた, "act", css or None)
        if 失敗か(結果):
            return _分類つき失敗(chr(10).join([*跡, str(結果)]), 結果.種類, _分類(結果))
        行たち = [*跡, 結果]
        分類 = _分類(結果)
        飛んだ = _ログインへ飛ばされたか(url, 着いた, html)
        if 飛んだ:
            行たち.append(f'操作の分類: ログイン画面に着いた（着いた {着いた}）')
        if 分類 != 分_比べていない:
            if 飛んだ:
                分類 = 分_操作後ログイン
            elif '〔確かめ: 変わらない〕' in 頭 and act[-1]['do'] not in _変わらなくてよい:
                分類 = 分_最後変わらず
        return 取得(chr(10).join(行たち), 分類)
    except Exception as e:
        return _道具の失敗(f"scrapling_net 失敗: {type(e).__name__}: {e}")


_梯子の段 = ("http", "stealth", "nodriver", "byparr", "browser")
_登らない = (分_無いページ, 分_ログイン)
_成否を言えない = (分_描画後も無い, 分_0件不明, 分_薄い, 分_本文不明, 分_比べていない, 分_状態不明, 分_検索0件)
_数えない種類 = ("環境", "入力")


def _場(url: str) -> str:
    """純粋関数。URL のホスト名。読めなければ空文字。"""
    from urllib.parse import urlsplit

    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def _成否の札(段: str, r) -> list:
    # 純粋関数。一回の結果を (道, 通ったか, 理由) の列にする。道の出来と言えない結果は空。
    分類 = _分類(r)
    if 失敗か(r):
        if 分類 in _登らない or getattr(r, '種類', '') in _数えない種類:
            return []
        return [(段, False, (str(r).splitlines() or [''])[0][:120])]
    if 分類 in (分_見えていない, 分_見えて切り詰め):
        return [('http', False, '描画前は見えない'), ('browser', True, '')]
    if 分類 in _成否を言えない:
        return []
    return [(段, True, '')]


def _覚える(url: str, 段: str, r) -> None:
    try:
        from scrapling_net import detour as 迂回路

        for 道, 通った, 理由 in _成否の札(段, r):
            迂回路.覚える("net:" + 道, 通った, 理由, 場=_場(url))
    except Exception:
        logging.getLogger(__name__).debug("蔵へ覚えられない", exc_info=True)


def _段の順(url: str) -> list:
    try:
        from scrapling_net import detour as 迂回路

        順 = 迂回路.引く(["net:" + 段 for 段 in _梯子の段], 場=_場(url))
        return [d.removeprefix("net:") for d in 順]
    except Exception:
        logging.getLogger(__name__).debug("蔵で並べられない（固定の順で登る）", exc_info=True)
        return list(_梯子の段)


def _梯子(url: str, css: str, timeout_s: int) -> str:
    跡 = []
    for 段 in _段の順(url):
        r = _一段(url, 段, css, timeout_s)
        _覚える(url, 段, r)
        if not 失敗か(r):
            if _分類(r) in (分_見えていない, 分_見えて切り詰め):
                跡.append('http✗(描画前は見えない)')
                段 = 'browser'
            return 取得(f'[梯子] {" → ".join(跡 + [段 + "✓"])}' + chr(10) + r, _分類(r) or 分_取れた)
        理由 = str(r).splitlines()[0][:160]
        if _分類(r) in _登らない:
            return _分類つき失敗(f'scrapling_net 失敗（梯子 {" → ".join(跡 + [段 + "✗"])}・無いページかログイン画面なので登らない）: {理由}', '外部', _分類(r))
        跡.append(f'{段}✗({理由.replace("scrapling_net 失敗: ", "")[:70]})')
    return _道具の失敗('scrapling_net 失敗: 梯子を全部登っても取れなかった' + chr(10) + chr(10).join(跡), 種類='外部')


# http の css 0 件はブラウザで数え直す。その分で取れていた結果まで時間切れにしない。
_見比べの余裕 = 30


def _外の待ち(mode: str, css: str, timeout_s: int) -> int:
    待ち = max(10, int(timeout_s))
    return 待ち + _見比べの余裕 if mode == 'http' else 待ち


def _一段(url: str, mode: str, css: str, timeout_s: int) -> str:
    ex = ThreadPoolExecutor(max_workers=1)
    try:
        return ex.submit(_fetch, url, mode, (css or None), timeout_s).result(
            timeout=_外の待ち(mode, css, timeout_s)
        )
    except Exception as e:
        return _道具の失敗(f'scrapling_net 失敗: {type(e).__name__}: {e}')
    finally:
        # with で待つと、時間切れの後も処理が終わるまで返れない
        ex.shutdown(wait=False)
