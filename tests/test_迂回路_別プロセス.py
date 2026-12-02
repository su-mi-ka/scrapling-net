# -*- coding: utf-8 -*-
"""scrapling_net の柵。"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from scrapling_net import detour as 迂回路

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _仮の蔵(tmp_path, monkeypatch):
    monkeypatch.setenv('SCRAPLING_NET_DETOUR_STORE', str(tmp_path / 'detours.json'))
    monkeypatch.delenv('SCRAPLING_NET_DETOUR_LEARN', raising=False)
    迂回路.忘れる()
    yield
    迂回路.忘れる()


def _読む(tmp_path):
    return json.loads((tmp_path / 'detours.json').read_text(encoding='utf-8'))


def _外から足す(tmp_path):
    蔵 = tmp_path / 'detours.json'
    d = json.loads(蔵.read_text(encoding='utf-8'))
    d['成績']['net:stealth'] = {'試': 3, '通': 3, '弾': 0, '最後に通った': 0.0, '最後に弾かれた': 0.0, '理由': ''}
    d['場の成績']['b.example'] = {'net:stealth': {'試': 3, '通': 3, '弾': 0, '理由': ''}}
    蔵.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
    未来 = time.time() + 5
    os.utime(蔵, (未来, 未来))


def test_別プロセスが書いた成績を消さない(tmp_path):
    迂回路.覚える('net:http', True, 場='a.example')
    _外から足す(tmp_path)
    迂回路.覚える('net:http', True, 場='a.example')
    d = _読む(tmp_path)
    assert d['成績']['net:stealth']['通'] == 3
    assert d['場の成績']['b.example']['net:stealth']['通'] == 3
    assert d['成績']['net:http']['通'] == 2


def test_別プロセスが書いた成績で順番を引く(tmp_path):
    迂回路.覚える('net:http', True, 場='a.example')
    _外から足す(tmp_path)
    assert 迂回路.見立て()['場の成績']['b.example']['net:stealth']['通'] == 3


def test_同時に書いても数が減らない(tmp_path):
    文 = "from scrapling_net import detour as 迂回路\nfor i in range(50):\n    迂回路.覚える('net:http', True, 場='a.example')\n"
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
    組 = [subprocess.Popen([sys.executable, '-c', 文], cwd=str(ROOT), env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) for _ in range(4)]
    for p in 組:
        _, err = p.communicate(timeout=120)
        assert p.returncode == 0, err.decode('utf-8', 'replace')[-500:]
    assert _読む(tmp_path)['成績']['net:http']['試'] == 200
