# -*- coding: utf-8 -*-
# 2026-11-05: act は一回ごとに使い捨てのセッションで動く。CLI は叩かず、渡す環境変数を見る。
import json
import threading

import pytest

import scrapling_net.agent_browser as ab
import scrapling_net.fetch as sf


class _返り:
    stdout = json.dumps({'success': True, 'data': {}})
    stderr = ''
    returncode = 0


@pytest.fixture
def cli(monkeypatch, tmp_path):
    呼び = []
    本体 = tmp_path / 'agent-browser.exe'
    本体.write_text('')
    monkeypatch.setattr(ab, '_BIN', str(本体))
    monkeypatch.setattr(ab, '_PROFILE', str(tmp_path / 'profile'))
    monkeypatch.setenv('AGENT_BROWSER_ENCRYPTION_KEY', '0' * 64)
    monkeypatch.setenv('USERPROFILE', str(tmp_path))
    monkeypatch.setenv('HOME', str(tmp_path))
    for 名 in ('AGENT_BROWSER_PROFILE', 'AGENT_BROWSER_RESTORE', 'AGENT_BROWSER_RESTORE_SAVE', 'AGENT_BROWSER_SESSION'):
        monkeypatch.delenv(名, raising=False)

    def run(args, **k):
        呼び.append((args[2:], k['env']))
        return _返り()

    monkeypatch.setattr(ab.subprocess, 'run', run)
    return 呼び


def test_普段は今までのセッションとプロファイル(cli):
    ab._叩く(['get', 'url'])
    env = cli[0][1]
    assert env['AGENT_BROWSER_SESSION'] == ab._SESSION
    assert env['AGENT_BROWSER_PROFILE'] == ab._PROFILE
    assert 'AGENT_BROWSER_RESTORE_SAVE' not in env


def test_使い捨ては別の名でプロファイルを使わず書き戻さない(cli):
    with ab.使い捨てのセッション() as 名:
        ab._叩く(['get', 'url'])
    env = cli[0][1]
    assert 名 != ab._SESSION and env['AGENT_BROWSER_SESSION'] == 名
    assert 'AGENT_BROWSER_PROFILE' not in env
    assert env['AGENT_BROWSER_RESTORE'] == ab._SESSION
    assert env['AGENT_BROWSER_RESTORE_SAVE'] == 'never'
    assert cli[-1][0] == ['close'] and cli[-1][1]['AGENT_BROWSER_SESSION'] == 名


def test_終わったら普段へ戻る(cli):
    with ab.使い捨てのセッション():
        ab._叩く(['get', 'url'])
    ab._叩く(['get', 'title'])
    assert cli[-1][1]['AGENT_BROWSER_SESSION'] == ab._SESSION


def test_叩かなければ閉じない(cli):
    with ab.使い捨てのセッション():
        pass
    assert cli == []


def test_例外でも閉じる(cli):
    with pytest.raises(ValueError):
        with ab.使い捨てのセッション():
            ab._叩く(['get', 'url'])
            raise ValueError('x')
    assert cli[-1][0] == ['close'] and ab._使い捨て.get() is None


def test_印のファイルを消す(cli, tmp_path):
    置き場 = tmp_path / '.agent-browser'
    置き場.mkdir()
    with ab.使い捨てのセッション() as 名:
        ab._叩く(['get', 'url'])
        印 = 置き場 / (名 + '.target')
        印.write_text('x')
    assert not 印.exists()


def test_同時に走っても混ざらない(cli):
    名たち = []
    揃い = threading.Barrier(2)

    def 走る():
        with ab.使い捨てのセッション() as 名:
            名たち.append(名)
            揃い.wait(5)
            ab._叩く(['get', 'url'])
            揃い.wait(5)
            ab._叩く(['get', 'title'])

    列 = [threading.Thread(target=走る) for _ in range(2)]
    for t in 列:
        t.start()
    for t in 列:
        t.join(10)
    assert len(set(名たち)) == 2
    for 名 in 名たち:
        自分の = [c[0] for c in cli if c[1]['AGENT_BROWSER_SESSION'] == 名]
        assert 自分の == [['get', 'url'], ['get', 'title'], ['close']]


def test_使い捨てでは手順を動かさない(cli):
    前 = [{'no': 0, 'do': 'open', 'url': 'u'}]
    ab._今の手順[:] = 前
    try:
        with ab.使い捨てのセッション():
            ab.agent_browser('open', url='https://a/')
            ab._手順に積む('click', '#a', '', None, '変わった')
        assert ab._今の手順 == 前
    finally:
        ab._今の手順.clear()


def test_actは使い捨ての中で走る(monkeypatch):
    見た = []

    def 取る(url, act, css):
        見た.append(ab._使い捨て.get())
        return 'status=200'

    monkeypatch.setattr(sf, '_操作して取る', 取る)
    sf.scrapling_net('https://a/', act=[{'do': 'click', 'target': '#a'}])
    assert 見た and 見た[0] and ab._使い捨て.get() is None


def test_actが無ければ使い捨てを使わない(monkeypatch):
    見た = []

    def 取る(*a):
        見た.append(ab._使い捨て.get())
        return 'status=200'

    monkeypatch.setattr(sf, '_fetch', 取る)
    sf.scrapling_net('https://a/')
    assert 見た == [None]
