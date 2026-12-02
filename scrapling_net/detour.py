# -*- coding: utf-8 -*-
"""取得の手段ごとの成績を蔵に残し、ホストごとに順番を確率で引く。"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import random
import threading
import time

logger = logging.getLogger(__name__)

_錠 = threading.Lock()
#: 道ごとの成績: {道: {"試": n, "通": n, "弾": n, "最後に通った": ts, "最後に弾かれた": ts, "理由": str}}
_成績: dict[str, dict] = {}
_場の成績: dict[str, dict[str, dict]] = {}
_読んだ = False
#: 最後に読み書きした時の蔵の印 (mtime_ns, size)。別プロセスが書くと変わる
_読んだ印 = None
#: プロセスをまたぐ錠の待ち秒と、持ち主が死んだと見なす古さ
_錠の待ち秒 = 10.0
_錠の古さ秒 = 30.0

#: 一つのホストの一つの道で覚える試行の上限。超えたら半分にして古い記録を薄める（サイトは変わる）
_場の窓 = 20
#: 覚えるホストの数の上限。超えたら一番長く触っていないホストから落とす
_場の上限 = 500
#: 記録の少ないホストが全体の成績から借りる試行の上限
_借りの上限 = 5.0
#: 渡された順の先頭の事前分布。一度通っただけで重い道へ飛ばないように強くしてある
_先頭の事前 = (6.0, 2.0)

#: 直近成功のボーナス（最後に通った > 最後に弾かれた の道を少し前へ）
_直近の重み = 0.10


def _保存先() -> str:
    override = (os.environ.get("SCRAPLING_NET_DETOUR_STORE") or "").strip()
    if override:
        return override
    try:
        from scrapling_net.paths import data_path
        return data_path("internet_detours.json")
    except Exception:
        return os.path.join(os.path.dirname(__file__), "..", "data", "internet_detours.json")


def 効いているか() -> bool:
    """退路。SCRAPLING_NET_DETOUR_LEARN=0 で一行も効かない（焼き込みの順のまま）。"""
    return (os.environ.get("SCRAPLING_NET_DETOUR_LEARN") or "1").strip().lower() not in (
        "0", "off", "false", "no")


def 忘れる() -> None:
    """プロセス内の状態を空へ戻す（柵＝テストの手すり。蔵のファイルは消さない）。"""
    global _成績, _場の成績, _読んだ, _読んだ印
    with _錠:
        _成績 = {}
        _場の成績 = {}
        _読んだ = False
        _読んだ印 = None


def _場の成績を読む(d) -> dict:
    出: dict[str, dict] = {}
    if not isinstance(d, dict):
        return 出
    for 場, 道たち in d.items():
        if not isinstance(道たち, dict):
            continue
        出[str(場)] = {
            str(道): {"試": int(v.get("試") or 0), "通": int(v.get("通") or 0),
                      "弾": int(v.get("弾") or 0), "理由": str(v.get("理由") or "")[:200]}
            for 道, v in 道たち.items() if isinstance(v, dict)
        }
    return 出


def _蔵の印():
    try:
        s = os.stat(_保存先())
        return (s.st_mtime_ns, s.st_size)
    except OSError:
        return None


@contextlib.contextmanager
def _蔵の錠():
    """プロセスをまたぐ錠（本体・無意識の子・学習の別プロセスが同じ蔵へ書く）。取れなければ False を渡す。"""
    道 = _保存先() + '.lock'
    取れた = False
    期限 = time.monotonic() + _錠の待ち秒
    try:
        os.makedirs(os.path.dirname(道) or '.', exist_ok=True)
        while True:
            try:
                os.close(os.open(道, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                取れた = True
                break
            except (FileExistsError, PermissionError):
                try:
                    if time.time() - os.stat(道).st_mtime > _錠の古さ秒:
                        os.remove(道)
                        continue
                except OSError:
                    pass
                if time.monotonic() >= 期限:
                    break
                time.sleep(random.uniform(0.005, 0.03))
            except OSError:
                break
        yield 取れた
    finally:
        if 取れた:
            try:
                os.remove(道)
            except OSError:
                pass


def _読む() -> None:
    """蔵が前に読んだ時から変わっていれば読み直す。読めない時はメモリの成績を保つ。"""
    global _読んだ, _読んだ印, _成績, _場の成績
    印 = _蔵の印()
    if _読んだ and 印 == _読んだ印:
        return
    _読んだ = True
    try:
        with open(_保存先(), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("成績"), dict):
            出: dict[str, dict] = {}
            for k, v in d["成績"].items():
                if not isinstance(v, dict):
                    continue
                出[str(k)] = {
                    "試": int(v.get("試") or 0), "通": int(v.get("通") or 0),
                    "弾": int(v.get("弾") or 0),
                    "最後に通った": float(v.get("最後に通った") or 0.0),
                    "最後に弾かれた": float(v.get("最後に弾かれた") or 0.0),
                    "理由": str(v.get("理由") or "")[:200],
                }
            _成績 = 出
            _場の成績 = _場の成績を読む(d.get("場の成績"))
        _読んだ印 = 印
    except FileNotFoundError:
        _読んだ印 = None
    except Exception:
        logger.debug("[迂回路] 蔵を読めない（今の成績のまま）", exc_info=True)
        _読んだ印 = 印


def _書く() -> None:
    global _読んだ印
    try:
        場所 = _保存先()
        os.makedirs(os.path.dirname(場所) or ".", exist_ok=True)
        仮 = f"{場所}.{os.getpid()}.tmp"
        with open(仮, "w", encoding="utf-8") as f:
            json.dump({"成績": _成績, "場の成績": _場の成績}, f, ensure_ascii=False, indent=1)
        for 残り in range(20, -1, -1):
            try:
                os.replace(仮, 場所)
                break
            except PermissionError:   # Windows では読んでいる相手が居ると置き換えられない
                if not 残り:
                    raise
                time.sleep(0.05)
        _読んだ印 = _蔵の印()
    except Exception:
        logger.debug("[迂回路] 蔵へ書けない（成績はプロセス内に残る）", exc_info=True)


def _場へ覚える(場: str, 道: str, 通った: bool, 理由: str) -> None:
    if not 場:
        return
    道たち = _場の成績.pop(場, {})
    _場の成績[場] = 道たち            # 触ったホストを後ろへ（古い順に落とすため）
    行 = 道たち.setdefault(道, {"試": 0, "通": 0, "弾": 0, "理由": ""})
    行["試"] += 1
    行["通" if 通った else "弾"] += 1
    if 理由:
        行["理由"] = str(理由)[:200]
    if 行["試"] > _場の窓:
        行["通"] //= 2
        行["弾"] //= 2
        行["試"] = 行["通"] + 行["弾"]
    while len(_場の成績) > _場の上限:
        del _場の成績[next(iter(_場の成績))]


def 覚える(道: str, 通った: bool, 理由: str = "", 場: str = "") -> None:
    """一つの道の結果を蔵へ。例外は外へ出さない。

    """
    if not 効いているか():
        return
    try:
        名 = str(道 or "").strip()
        if not 名:
            return
        with _錠, _蔵の錠() as 取れた:
            _読む()
            行 = _成績.setdefault(名, {"試": 0, "通": 0, "弾": 0,
                                       "最後に通った": 0.0, "最後に弾かれた": 0.0, "理由": ""})
            行["試"] += 1
            いま = time.time()
            if 通った:
                行["通"] += 1
                行["最後に通った"] = いま
            else:
                行["弾"] += 1
                行["最後に弾かれた"] = いま
            if 理由:
                行["理由"] = str(理由)[:200]
            _場へ覚える(str(場 or "").strip().lower(), 名, 通った, 理由)
            if 取れた:
                _書く()
            else:
                logger.debug("[迂回路] 蔵の錠が取れない（今回は書かない）")
    except Exception:
        logger.debug("[迂回路] 覚えるで転んだ", exc_info=True)


def _点(名: str) -> float:
    行 = _成績.get(名)
    if not 行:
        return 0.5                      # 未知の道は中立（ラプラス (0+1)/(0+2)）
    試, 通 = int(行.get("試") or 0), int(行.get("通") or 0)
    s = (通 + 1.0) / (試 + 2.0)
    if float(行.get("最後に通った") or 0.0) > float(行.get("最後に弾かれた") or 0.0):
        s += _直近の重み
    return s


def 並べる(道たち: list[str], 先頭: str | None = None) -> list[str]:
    """道たちを実測の成績で並べ替える。**集合は変えない**（道は消さない・足さない）。

    - 先頭（明示指定）は成績に依らず必ず先頭。
    - 退路が効いている・蔵が読めない日は**渡された順のまま**。
    - 同点は渡された順を保つ（sort の安定性）。
    """
    順 = [str(d) for d in (道たち or []) if str(d or "").strip()]
    try:
        if not 効いているか() or len(順) <= 1:
            pass
        else:
            with _錠:
                _読む()
                頭: list[str] = []
                体 = 順
                if 先頭 and 先頭 in 順:
                    頭 = [先頭]
                    体 = [d for d in 順 if d != 先頭]
                体 = sorted(体, key=lambda d: -_点(d))
                順 = 頭 + 体
    except Exception:
        logger.debug("[迂回路] 並べるで転んだ（渡された順のまま）", exc_info=True)
    if 先頭 and 先頭 in 順 and 順[0] != 先頭:
        順 = [先頭] + [d for d in 順 if d != 先頭]
    return 順


def _事前(位置: int) -> tuple[float, float]:
    """純粋関数。渡された順を事前分布にする。後ろの道ほど期待を低く置く。"""
    return _先頭の事前 if 位置 == 0 else (1.0, 2.0 + 位置)


def _引く点(道: str, 位置: int, 場の行: dict, 乱) -> float:
    a, b = _事前(位置)
    行 = 場の行.get(道) or {}
    全 = _成績.get(道) or {}
    全試 = int(全.get("試") or 0)
    借り = min(max(0.0, _借りの上限 - int(行.get("試") or 0)), float(全試))
    if 借り > 0:
        率 = int(全.get("通") or 0) / 全試
        a += 借り * 率
        b += 借り * (1.0 - 率)
    return 乱.betavariate(a + int(行.get("通") or 0), b + int(行.get("弾") or 0))


def 引く(道たち: list[str], 場: str = "", 乱=None) -> list[str]:
    """道たちをホストごとの成績から確率で引いて並べる（トンプソン抽出・2026-11-04）。

    集合は変えない。通りやすい道ほど前へ出るが、弾かれ続けた道にも先頭の確率が残るので、
    サイトが変わった日に追いつける。記録が一つも無ければ渡された順のまま。
    """
    順 = [str(d) for d in (道たち or []) if str(d or "").strip()]
    try:
        if not 効いているか() or len(順) <= 1:
            return 順
        乱 = 乱 or random
        with _錠:
            _読む()
            場の行 = _場の成績.get(str(場 or "").strip().lower()) or {}
            if not any(d in 場の行 or d in _成績 for d in 順):
                return 順
            点 = {d: _引く点(d, i, 場の行, 乱) for i, d in enumerate(順)}
        return sorted(順, key=lambda d: -点[d])
    except Exception:
        logger.debug("[迂回路] 引くで転んだ（渡された順のまま）", exc_info=True)
        return 順


def 見立て() -> dict:
    """計器。道ごとの成績と今の並び。読むだけ。"""
    try:
        with _錠:
            _読む()
            return {"効いている": 効いているか(), "蔵": _保存先(),
                    "成績": {k: dict(v) for k, v in _成績.items()},
                    "場の成績": {場: {k: dict(v) for k, v in 行たち.items()} for 場, 行たち in _場の成績.items()}}
    except Exception:
        return {"効いている": 効いているか(), "蔵": "", "成績": {}, "場の成績": {}}
