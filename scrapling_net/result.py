"""道具の返りを成功と失敗に型で分ける。失敗は str の子で、種類を属性に持つ。"""
from __future__ import annotations

import asyncio
import subprocess
import sys

__all__ = ["失敗", "失敗か", "種類を決める", "添え書き"]

種類の一覧 = ("環境", "入力", "外部", "時間切れ", "内部", "中身")

_時間切れの型: tuple[type, ...] = (TimeoutError, asyncio.TimeoutError, subprocess.TimeoutExpired)
_環境の型: tuple[type, ...] = (ImportError, NotImplementedError)
_入力の型: tuple[type, ...] = (ValueError, TypeError, KeyError, IndexError, LookupError)


def _名で判る(e: BaseException) -> str | None:
    """httpx 等を import せずに型名で分ける（道具ごとに依存が違うので）。"""
    名 = {c.__name__ for c in type(e).__mro__}
    if 名 & {"TimeoutException", "ReadTimeout", "ConnectTimeout", "Timeout"}:
        return "時間切れ"
    if 名 & {"HTTPStatusError", "HTTPError", "RequestError", "ConnectError",
            "ConnectionError", "URLError", "SSLError", "ClientError", "TransportError"}:
        return "外部"
    if 名 & {"PatternError", "error", "ParseError", "ExpatError"}:   # re.error・xml の解析
        return "入力"
    if "net::ERR_" in str(e):
        return "外部"
    return None


def 種類を決める(e: BaseException | None) -> str:
    if e is None:
        return "内部"
    if isinstance(e, _時間切れの型):
        return "時間切れ"
    by_name = _名で判る(e)
    if by_name:
        return by_name
    if isinstance(e, _環境の型):
        return "環境"
    if isinstance(e, FileNotFoundError):
        # 実行ファイルが無い（WinError 2 を伴う subprocess）なら環境、それ以外は入力（道の誤り）
        return "環境" if getattr(e, "winerror", None) in (2, 3, 193) and not getattr(e, "filename", None) else "入力"
    if isinstance(e, PermissionError):
        return "外部"
    if isinstance(e, (ConnectionError, OSError)):
        return "外部"
    if isinstance(e, _入力の型):
        return "入力"
    return "内部"


class 失敗(str):
    """失敗の返り。str としてはそのまま本文、属性で種類と元の例外を持つ。"""

    種類: str
    例外型: str

    def __new__(cls, 本文: object = "", *, 例外: BaseException | None = None,
                種類: str | None = None) -> "失敗":
        self = super().__new__(cls, str(本文))
        if 例外 is None:
            例外 = sys.exc_info()[1]          # except の中で作られた時は捕まえた例外を拾う
        if 種類 is not None and 種類 not in 種類の一覧:
            種類 = "内部"
        self.種類 = 種類 or 種類を決める(例外)
        self.例外型 = type(例外).__name__ if 例外 is not None else ""
        return self

    def __repr__(self) -> str:   # ログで型が見えるように
        return f"失敗[{self.種類}]({str.__repr__(self)})"

    def __reduce__(self):        # pickle / copy で型と種類を保つ
        return (_戻す, (str(self), self.種類, self.例外型))


def _戻す(本文: str, 種類: str, 例外型: str) -> 失敗:
    v = 失敗(本文, 種類=種類)
    v.例外型 = 例外型
    return v


def 失敗か(v: object) -> bool:
    """型で失敗か。★ 名前と __module__ で見る（2026-10-31）——このモジュールを reload すると
    失敗の型が作り直され、前の代の型で作られた返り（他の道具が握っている型）が isinstance から外れる。"""
    return any(c.__name__ == "失敗" and c.__module__ == __name__ for c in type(v).__mro__)


def 添え書き(v: object) -> str:
    """器へ渡す返りの末尾に足す一行。種類ごとに次の一手を変える。失敗でなければ空。"""
    if not 失敗か(v):
        return ""
    if v.種類 == "時間切れ":
        return ("〔失敗・時間切れ〕返事が来なかっただけで、実行されなかったとは限らない。"
                "書く・送る・押す操作なら、やり直す前に結果を見て確かめる。")
    if v.種類 == "環境":
        return ("〔失敗・環境〕この機体に部品が無い。同じ引数で呼び直しても通らない。"
                "")
    if v.種類 == "入力":
        return "〔失敗・入力〕引数が合っていない。直して呼び直せば通りうる。"
    if v.種類 == "外部":
        return "〔失敗・外部〕相手に届かないか断られた。相手の側が起きているかを先に見る。"
    if v.種類 == "中身":
        return ("〔失敗・中身〕ファイルは開けたが本文が無いか化けている。同じ道具で読み直さず、"
                "読み方を変える（OCR・別のエンジン・see_image で絵として見る）。")
    return "〔失敗・内部〕道具の中で落ちた。同じ呼び方を繰り返さない。"
