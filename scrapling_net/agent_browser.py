# -*- coding: utf-8 -*-
"""agent-browser でブラウザを操作し、押した後に効いたかを前後比較で確かめる。"""
from __future__ import annotations

import difflib
import json
import os
import re
import secrets
import shutil
import subprocess
import time

import contextvars
import logging
import uuid
from contextlib import contextmanager

from scrapling_net.paths import data_path
from scrapling_net.result import 失敗 as _道具の失敗

_BIN = os.environ.get("AGENT_BROWSER_BIN") or shutil.which("agent-browser") or data_path("tools", "bin", "agent-browser.exe" if os.name == "nt" else "agent-browser")
_SESSION = "scrapling_net"
_PROFILE = data_path("browser", "agent_browser")
_CHROME_候補 = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    "/usr/bin/google-chrome", "/usr/bin/chromium",
)
_分からないの印 = ("outcome_unknown", "page_wedged", "timeout", "timed out", "reached the daemon")
_落ち着き秒 = 1.5
_ACT = ("click", "dblclick", "fill", "type", "press", "select", "check", "uncheck", "hover", "scroll", "wait", "frame")


# 2026-11-05 ご主人様「actのセッション分けろ」: 同じセッションだと、同時に走る act がページを奪い合う。
# act 一回ごとに使い捨てのブラウザを立てる。同じプロファイルは同時に開けないので使わず（Chrome が exit 21）、
# ログインは保存済みの状態を読むだけで書き戻さない。
_使い捨て: contextvars.ContextVar = contextvars.ContextVar("agent_browser_使い捨て", default=None)


def _閉じて片づける(名: str) -> None:
    try:
        d = _叩く(["close"], 30)
        if not d.get("success"):
            logging.getLogger(__name__).warning("使い捨てのセッションを閉じられない: %s %s", 名, d.get("error"))
    except Exception:
        logging.getLogger(__name__).warning("使い捨てのセッションを閉じられない: %s", 名, exc_info=True)
    # close の後も .target だけ残る（2026-11-05 実測）
    try:
        os.remove(os.path.join(os.path.expanduser("~"), ".agent-browser", f"{名}.target"))
    except OSError:
        pass


@contextmanager
def 使い捨てのセッション():
    """この中の呼び出しを専用のセッションへ向ける。一度も叩かなければ閉じない。"""
    札 = {"名": f"{_SESSION}_act_{uuid.uuid4().hex[:12]}", "叩いた": False}
    鍵 = _使い捨て.set(札)
    try:
        yield 札["名"]
    finally:
        try:
            if 札["叩いた"]:
                _閉じて片づける(札["名"])
        finally:
            _使い捨て.reset(鍵)


def _chrome() -> str:
    if os.environ.get("AGENT_BROWSER_EXECUTABLE_PATH"):
        return os.environ["AGENT_BROWSER_EXECUTABLE_PATH"]
    for p in _CHROME_候補:
        if p and os.path.isfile(p):
            return p
    return ""


def _暗号鍵() -> str:
    """状態ファイル（cookie）を AES-256-GCM で包む鍵。無ければ一度だけ作る（*.key は git の外）。"""
    if os.environ.get("AGENT_BROWSER_ENCRYPTION_KEY"):
        return os.environ["AGENT_BROWSER_ENCRYPTION_KEY"]
    path = data_path("agent_browser_state.key")
    try:
        k = open(path, encoding="ascii").read().strip()
        if len(k) == 64:
            return k
    except OSError:
        pass
    k = secrets.token_hex(32)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="ascii") as f:
        f.write(k)
    return k


def _叩く(args: list[str], timeout_s: float = 30, headed: bool = False, stdin: str | None = None) -> dict:
    """CLI を一回叩いて JSON を返す。返りは常に {success, data, error, _時間切れ?}。"""
    if not os.path.isfile(_BIN):
        raise FileNotFoundError(f"agent-browser が無い: {_BIN}")
    env = dict(os.environ)
    札 = _使い捨て.get()
    if 札:
        札["叩いた"] = True
        env["AGENT_BROWSER_SESSION"] = 札["名"]
        env.pop("AGENT_BROWSER_PROFILE", None)
        env["AGENT_BROWSER_RESTORE_SAVE"] = "never"
        env["AGENT_BROWSER_IDLE_TIMEOUT"] = "5m"   # 閉じ損ねても残り続けない
    else:
        env["AGENT_BROWSER_SESSION"] = _SESSION
        env.setdefault("AGENT_BROWSER_PROFILE", _PROFILE)
    env.setdefault("AGENT_BROWSER_IDLE_TIMEOUT", "30m")
    env.setdefault("AGENT_BROWSER_DEFAULT_TIMEOUT", "8000")
    env.setdefault("AGENT_BROWSER_RESTORE", _SESSION)
    env.setdefault("AGENT_BROWSER_ENCRYPTION_KEY", _暗号鍵())
    ch = _chrome()
    if ch:
        env["AGENT_BROWSER_EXECUTABLE_PATH"] = ch
    if headed:
        env["AGENT_BROWSER_HEADED"] = "1"
    os.makedirs(_PROFILE, exist_ok=True)
    try:
        r = subprocess.run([_BIN, "--json", *args], capture_output=True, timeout=timeout_s, input=stdin,
                           env=env, encoding="utf-8", errors="replace",
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return {"success": False, "data": None, "error": f"timeout ({timeout_s}s)", "_時間切れ": True}
    out = (r.stdout or "").strip()
    try:
        d = json.loads(out.splitlines()[-1]) if out else {}
    except (json.JSONDecodeError, IndexError):
        d = {}
    if isinstance(d, list):
        return {"success": all(isinstance(x, dict) and x.get("error") is None and x.get("success", True)
                               for x in d), "data": d, "error": None}
    if not isinstance(d, dict) or "success" not in d:
        return {"success": False, "data": None,
                "error": (out or r.stderr or f"exit={r.returncode}")[:500]}
    return d


def _分からないか(err: str) -> bool:
    e = (err or "").lower()
    return any(m in e for m in _分からないの印)


def _観る(headed: bool) -> dict | None:
    """URL・題・ツリー（確かめ用の全体）を取る。取れなければ None（＝分からない材料）。"""
    u = _叩く(["get", "url"], 15, headed)
    t = _叩く(["get", "title"], 15, headed)
    s = _叩く(["snapshot"], 20, headed)
    if not (u.get("success") and s.get("success")):
        return None
    return {
        "url": (u.get("data") or {}).get("url", ""),
        "title": (t.get("data") or {}).get("title", "") if t.get("success") else "",
        "tree": (s.get("data") or {}).get("snapshot", ""),
    }


def _判定(前: dict | None, 後: dict | None, 出来事=()) -> tuple[str, list[str]]:
    """純粋関数。前後の観測から 変わった／変わらない／分からない と差分の行を返す。"""
    if 前 is None or 後 is None:
        return "分からない", ["前か後の観測が取れなかった"]
    行: list[str] = []
    if 前["url"] != 後["url"]:
        行.append(f"URL: {前['url']} → {後['url']}")
    if 前.get("title") != 後.get("title"):
        行.append(f"題: {前.get('title')} → {後.get('title')}")
    a, b = (前["tree"] or "").splitlines(), (後["tree"] or "").splitlines()
    if a != b:
        d = [x for x in difflib.unified_diff(a, b, lineterm="", n=0)
             if x[:1] in "+-" and not x.startswith(("+++", "---"))]
        行.append(f"ツリー: +{sum(1 for x in d if x[0] == '+')} -{sum(1 for x in d if x[0] == '-')} 行")
        行.extend(x[:160] for x in d[:12])
    行.extend(出来事)   # 窓が開いた・送信した＝ツリーに出なくても効いた印
    if 後["tree"].strip() in ("", "(empty page)"):
        return "分からない", 行 + ["後のページが空（読み込みの途中かもしれない）"]
    return ("変わった" if 行 else "変わらない"), 行


def _操作できる要素(headed: bool, 上限: int = 4000) -> str:
    s = _叩く(["snapshot", "-i", "-c"], 20, headed)
    if not s.get("success"):
        return f"（要素の一覧は取れず: {s.get('error')}）"
    t = (s.get("data") or {}).get("snapshot", "") or "(操作できる要素なし)"
    return t if len(t) <= 上限 else t[:上限] + f"\n…（{len(t)}字中{上限}字で切った）"


def _落ち着くまで見る(前: dict | None, settle_s: float, headed: bool) -> dict | None:
    """変わって _落ち着き秒 同じままなら返す。変わらなければ settle_s 秒まで見る（networkidle は広告で静まらない）。"""
    期限 = time.monotonic() + max(0.5, float(settle_s))
    直前 = None
    同じ始まり = 0.0
    while True:
        time.sleep(0.4)
        今 = _観る(headed)
        t = time.monotonic()
        if 今 != 直前:
            直前, 同じ始まり = 今, t
        elif 今 is not None and 今 != 前 and t - 同じ始まり >= _落ち着き秒:
            return 今
        if t >= 期限:
            return 今


def _窓を閉じる(d: dict, 答え: str, headed: bool) -> str:
    """開いた窓を閉じて札の一行を返す。閉じないと次の命令が30秒止まる（2026-11-04 実測）。
    alert は答えが無いので閉じ、confirm/prompt は頼まれない限り断る（確定を黙って押さない）。"""
    v = d.get("data")
    if not (isinstance(v, dict) and v.get("dialogOpened")):
        return ""
    s = _叩く(["dialog", "status"], 10, headed).get("data") or {}
    種 = s.get("type") or "alert"
    動詞 = "accept" if 種 == "alert" or 答え == "accept" else "dismiss"
    r = _叩く(["dialog", 動詞], 10, headed)
    結末 = "閉じた" if r.get("success") else f"閉じられなかった: {r.get('error')}"
    return f"窓: {種}「{s.get('message') or ''}」を {動詞} で{結末}"


def _送信の行(reqs, 頁: str) -> list[str]:
    """純粋関数。同じホストへの POST だけを行にする。本文と query は秘密が入るので残さない。"""
    from urllib.parse import urlsplit

    host = urlsplit(頁 or "").hostname
    行 = []
    for r in reqs or []:
        u = urlsplit(str((r or {}).get("url") or ""))
        if host and u.hostname == host:
            行.append(f"送信: POST {u.scheme}://{u.netloc}{u.path}")
    return 行


def _パスワード欄か(target: str, headed: bool = False) -> bool:
    """選択子の字面では分からない欄（#pin 等）を type で見分ける。"""
    if not target:
        return False
    d = _叩く(["get", "attr", target, "type"], 15, headed)
    return bool(d.get("success")) and str((d.get("data") or {}).get("value") or "").lower() == "password"


def _待ちの命令(target: str, text: str) -> list[str]:
    return ["wait", target] if target else ["wait", "--text", text]


def _落ちた(d: dict, 何: str):
    err = str(d.get("error") or "")
    if d.get("_時間切れ") or _分からないか(err):
        return _道具の失敗(f"〔分からない〕{何}: {err}（実行されたかは不明。押し直す前に snapshot で見る）",
                          種類="時間切れ")
    return _道具の失敗(f"{何}が失敗: {err}", 種類="入力" if "ref" in err.lower() or "not found" in err.lower() else "外部")


def _今のURL(headed: bool = False) -> str:
    d = _叩く(["get", "url"], 15, headed)
    return (d.get("data") or {}).get("url", "") if d.get("success") else ""


_ステータスの式 = '(() => { const n = performance.getEntriesByType("navigation")[0]; if (!n || n.name.split("#")[0] !== location.href.split("#")[0]) return null; return n.responseStatus ?? null; })()'


def _今のステータス(headed: bool = False):
    d = _叩く(["eval", _ステータスの式], 15, headed)
    v = (d.get("data") or {}).get("result") if d.get("success") else None
    return v if type(v) is int and 100 <= v <= 599 else "?"


def _ページのHTML(headed: bool = False):
    """今のページ全体の HTML。get html は要素の中身しか返さないので eval で取る（2026-11-04 実測）。"""
    d = _叩く(["eval", "document.documentElement.outerHTML"], 30, headed)
    if not d.get("success"):
        return _落ちた(d, "HTML の取得")
    h = (d.get("data") or {}).get("result")
    if not isinstance(h, str) or not h.strip():
        return _道具の失敗("HTML の取得: 中身が空", 種類="外部")
    return h


def _フレームのHTML(headed: bool = False):
    """frame に入っている時の HTML。eval は外のページを読むので get html で取る（2026-11-04 実測）。"""
    d = _叩く(["get", "html", "html"], 30, headed)
    if not d.get("success"):
        return _落ちた(d, "frame の HTML の取得")
    h = (d.get("data") or {}).get("html")
    if not isinstance(h, str) or not h.strip():
        return _道具の失敗("frame の HTML の取得: 中身が空", 種類="外部")
    return f"<html>{h}</html>"


# ── 手順の記録と再生（LLM を呼ばずに再生し、壊れた段だけ返す） ──────────────
_手順の棚 = data_path("agent_browser", "手順")
_今の手順: list[dict] = []          # 最後の open から、効いた操作だけを積む
_足場で書ける = ("click", "fill", "check", "uncheck", "hover")   # find の動詞へ写せる操作
_秘密の印 = ("password", "パスワード", "暗証", "passcode", "••")


def _足場(tree: str, ref: str) -> dict | None:
    """純粋関数。ツリーの行から @eN の役と名を拾う（再生では番号が変わるので役と名で探し直す）。"""
    r = ref.lstrip("@")
    for line in (tree or "").splitlines():
        if f"ref={r}]" in line or f"ref={r}," in line:
            m = re.match(r'\s*-\s*(\w+)(?:\s+"((?:[^"\\]|\\.)*)")?', line)
            if not m:
                return None
            return {"role": m.group(1), "name": (m.group(2) or "").strip(),
                    "secret": any(k in line.lower() for k in _秘密の印)}
    return None


def _段の命令(段: dict, 秘密: dict | None = None) -> list[str]:
    """純粋関数。記録した一段を CLI の命令へ写す。秘密の段は 秘密[番号] で埋める（無ければ KeyError）。"""
    do = 段["do"]
    if do == "open":
        return ["open", 段["url"]]
    text = 段.get("text")
    if 段.get("secret"):
        text = (秘密 or {})[str(段["no"])]
    if do == "press":
        return ["press", text or ""]
    if do == "scroll":
        return ["scroll", text or "down"]
    if do == "wait":
        return _待ちの命令(段.get("target") or "", text or "")
    loc = 段.get("locator")
    if loc and do in _足場で書ける and do != "uncheck":   # find は uncheck を持たない
        cmd = ["find", "role", loc["role"], do]
        if do == "fill":
            cmd.append(text or "")
        if loc.get("name"):
            cmd += ["--name", loc["name"], "--exact"]
        return cmd
    return [do, 段["target"]] + ([text or ""] if do in ("fill", "type", "select") else [])


def _手順に積む(do: str, target: str, text: str, 前: dict | None, 札: str, 秘密の欄: bool = False) -> None:
    if _使い捨て.get():
        return
    if 札 not in ("変わった", "変わらない"):
        return
    段: dict = {"no": len(_今の手順), "do": do, "target": target, "text": text}
    if target.startswith("@") and 前:
        loc = _足場(前.get("tree", ""), target)
        if loc and do in _足場で書ける and do != "uncheck":
            段["locator"] = {"role": loc["role"], "name": loc["name"]}
        if loc and loc.get("secret"):
            段["secret"] = True
    if 秘密の欄 or any(k in (target or "").lower() for k in ("password", "passwd")):
        段["secret"] = True
    if 段.get("secret"):
        段["text"] = None  # 秘密は棚に残さない
    _今の手順.append(段)


def _保存(name: str, 終わりのURL: str) -> str:
    if not re.fullmatch(r"[\w\-ぁ-んァ-ヶ一-龠ー]{1,60}", name or ""):
        return _道具の失敗("name は 1〜60 字の語（記号なし）で", 種類="入力")
    if not _今の手順 or _今の手順[0]["do"] != "open":
        return _道具の失敗("積んだ手順が無い（open からやり直す）", 種類="入力")
    os.makedirs(_手順の棚, exist_ok=True)
    doc = {"name": name, "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
           "end_url": 終わりのURL, "steps": list(_今の手順)}
    path = os.path.join(_手順の棚, f"{name}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    秘密 = [str(x["no"]) for x in _今の手順 if x.get("secret")]
    return (f"〔保存した〕{name}（{len(_今の手順)} 段・終わりの URL {終わりのURL}）{path}"
            + (f"\n秘密の段 {', '.join(秘密)} は値を残していない。再生では secrets={{\"番号\": 値}} で渡す" if 秘密 else ""))


def _再生(name: str, 秘密: dict | None, headed: bool) -> str:
    path = os.path.join(_手順の棚, f"{name}.json")
    if not os.path.isfile(path):
        return _道具の失敗(f"手順が無い: {name}", 種類="入力")
    doc = json.load(open(path, encoding="utf-8"))
    try:
        cmds = [_段の命令(x, 秘密) for x in doc["steps"]]
    except KeyError as e:
        return _道具の失敗(f"秘密の段 {e} の値が secrets に無い（叩く前に止めた）", 種類="入力")
    d = _叩く(["batch", "--bail"], 30 + 20 * len(cmds), headed, stdin=json.dumps(cmds, ensure_ascii=False))
    結果 = d.get("data") if isinstance(d.get("data"), list) else None
    if 結果 is None and isinstance(d, dict) and isinstance(d.get("results"), list):
        結果 = d["results"]
    if 結果 is None:
        return _落ちた(d, f"replay {name}") if not d.get("success") else _道具の失敗(
            f"replay {name}: 段ごとの結果が読めない（送ったかは不明・snapshot で見る）", 種類="時間切れ")
    for i, r in enumerate(結果):
        if not (isinstance(r, dict) and r.get("error") is None and r.get("success", True)):
            err = (r or {}).get("error") if isinstance(r, dict) else r
            return _道具の失敗(f"〔再生: 段 {i} で壊れた〕{doc['steps'][i]['do']} {doc['steps'][i].get('target') or doc['steps'][i].get('url')}: {err}"
                              + (f"（段 0〜{i - 1} は通った。" if i else "（一段も通っていない。") + "ここから先は snapshot を見て手で進める）", 種類="外部")
    if len(結果) < len(cmds):
        return _道具の失敗(f"〔再生〕{len(cmds)} 段中 {len(結果)} 段しか返らなかった", 種類="時間切れ")
    _叩く(["wait", "--load", "networkidle"], 12, headed)
    u = _叩く(["get", "url"], 15, headed)
    今 = (u.get("data") or {}).get("url", "") if u.get("success") else ""
    if not 今:
        札 = "分からない（終わりの URL が取れず）"
    elif 今 == doc.get("end_url"):
        札 = "記録と同じ所に着いた"
    else:
        return _道具の失敗(f"〔送った: {len(cmds)} 段〕〔確かめ: 着いた所が違う〕記録 {doc.get('end_url')} → 今 {今}"
                          "（段は全部通ったが結果が違う。snapshot で見る）", 種類="外部")
    return f"〔送った: {len(cmds)} 段〕〔確かめ: {札}〕{今}\n{_操作できる要素(headed)}"


def agent_browser(action: str, url: str = "", do: str = "", target: str = "", text: str = "",
                  settle_s: float = 5, headed: bool = False, name: str = "",
                  secrets: dict | None = None, dialog: str = "dismiss") -> str:
    try:
        if action == "open":
            if not url:
                return _道具の失敗("open には url が要る", 種類="入力")
            d = _叩く(["open", url], 60, headed)
            if not d.get("success"):
                return _落ちた(d, "open")
            _叩く(["wait", "--load", "load"], 20, headed)
            v = d.get("data") or {}
            if not _使い捨て.get():   # 使い捨ての道は、ボクが積んでいる手順を動かさない
                _今の手順.clear()
                _今の手順.append({"no": 0, "do": "open", "url": url})
            return f"〔開いた〕{v.get('title', '')}  {v.get('url', '')}\n{_操作できる要素(headed)}"
        if action == "snapshot":
            return _操作できる要素(headed)
        if action == "save":
            u = _叩く(["get", "url"], 15, headed)
            if not u.get("success"):
                return _落ちた(u, "save（今の URL）")
            return _保存(name, (u.get("data") or {}).get("url", ""))
        if action == "replay":
            if not name:
                return _道具の失敗("replay には name が要る", 種類="入力")
            return _再生(name, secrets, headed)
        if action == "recipes":
            if not os.path.isdir(_手順の棚):
                return "（手順はまだ一つも無い）"
            行 = []
            for fn in sorted(os.listdir(_手順の棚)):
                if fn.endswith(".json"):
                    doc = json.load(open(os.path.join(_手順の棚, fn), encoding="utf-8"))
                    秘 = [str(x["no"]) for x in doc.get("steps", []) if x.get("secret")]
                    行.append(f"- {doc.get('name')}｜{len(doc.get('steps', []))} 段｜{doc.get('saved_at')}｜終わり {doc.get('end_url')}"
                             + (f"｜秘密の段 {','.join(秘)}" if 秘 else ""))
            return "\n".join(行) or "（手順はまだ一つも無い）"
        if action == "connect":
            if not url:
                return _道具の失敗("connect には url（CDP のポートか ws:// の URL）が要る", 種類="入力")
            d = _叩く(["connect", url], 30, headed)
            if not d.get("success"):
                return _落ちた(d, "connect")
            return f"〔つないだ〕{url}\n{_操作できる要素(headed)}"
        if action == "read":
            d = _叩く(["read", url] if url else ["read"], 60, headed)
            if not d.get("success"):
                return _落ちた(d, "read")
            v = d.get("data")
            t = v if isinstance(v, str) else (v or {}).get("text") or (v or {}).get("content") or json.dumps(v, ensure_ascii=False)
            if not str(t).strip():
                return _道具の失敗("read: 本文が空", 種類="外部")
            return t if len(t) <= 8000 else t[:8000] + f"\n…（{len(t)}字中8000字で切った）"
        if action == "close":
            d = _叩く(["close"], 30, headed)
            return "〔閉じた〕" if d.get("success") else _落ちた(d, "close")
        if action == "act":
            if do not in _ACT:
                return _道具の失敗(f"do は {'/'.join(_ACT)} のどれか", 種類="入力")
            if do in ("fill", "type", "select") and not text:
                return _道具の失敗(f"{do} には text が要る", 種類="入力")
            if do == "wait":
                if not (target or text):
                    return _道具の失敗("wait には target か text が要る", 種類="入力")
                args = _待ちの命令(target, text)
            elif do == "press":
                args = ["press", text or target]
            elif do == "scroll":
                args = ["scroll", text or "down"]
            else:
                if not target:
                    return _道具の失敗("act には target（@eN か CSS）が要る", 種類="入力")
                args = [do, target] + ([text] if do in ("fill", "type", "select") else [])
            秘密の欄 = do in ("fill", "type") and _パスワード欄か(target, headed)
            前 = _観る(headed)
            _叩く(["network", "requests", "--clear"], 15, headed)
            d = _叩く(args, 30, headed)
            if not d.get("success"):
                if do == "wait" and not d.get("_時間切れ"):
                    return _道具の失敗(f"待った物が出なかった: {target or text}（{d.get('error')}）", 種類="時間切れ")
                return _落ちた(d, f"act {do}")
            窓 = _窓を閉じる(d, dialog, headed)
            後 = _落ち着くまで見る(前, settle_s, headed)
            送り = _叩く(["network", "requests", "--method", "POST"], 15, headed)
            送信 = _送信の行((送り.get("data") or {}).get("requests"), (前 or {}).get("url", "")) if 送り.get("success") else []
            札, 行 = _判定(前, 後, ([窓] if 窓 else []) + 送信)
            _手順に積む(do, target, text, 前, 札, 秘密の欄)
            頭 = f"〔送った: {do} {target or text}〕〔確かめ: {札}〕"
            body = "\n".join(行) if 行 else f"{settle_s} 秒見たが URL・題・ツリーとも前と同じ"
            return f"{頭}\n{body}\n— 今の操作できる要素 —\n{_操作できる要素(headed)}"
        return _道具の失敗(f"action が分からない: {action}", 種類="入力")
    except FileNotFoundError as e:
        return _道具の失敗(str(e), 例外=e, 種類="環境")
    except Exception as e:  # noqa: BLE001 — 失敗は型で返す
        return _道具の失敗(f"agent_browser: {type(e).__name__}: {e}", 例外=e)
