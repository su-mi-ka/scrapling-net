"""setup.sh は、管理者の権限が無い Linux でも最後まで進む。偽の uv と npm を PATH の頭に置いて確かめる。"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SH = shutil.which("sh")
pytestmark = pytest.mark.skipif(SH is None, reason="sh が無い")


def _run(tmp_path, uv: str, npm: str):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    shutil.copy(ROOT / "setup.sh", tmp_path / "setup.sh")
    for name, body in (("uv", uv), ("npm", npm)):
        f = bin_ / name
        f.write_bytes(("#!/bin/sh\necho \"" + name + " $*\" >> \"$CALLS\"\n" + body + "\nexit 0\n").encode())
        f.chmod(0o755)
    calls = tmp_path / "calls.txt"
    env = dict(os.environ, HOME=tmp_path.as_posix(), CALLS=calls.as_posix())
    env["PATH"] = str(bin_) + os.pathsep + env["PATH"]
    p = subprocess.run([SH, "setup.sh"], cwd=tmp_path, env=env, capture_output=True, timeout=60)
    return p.returncode, calls.read_text(encoding="utf-8"), p.stdout.decode("utf-8", "replace")


def test_権限が無くても最後まで進む(tmp_path):
    rc, calls, out = _run(
        tmp_path,
        'case "$*" in *"scrapling install"*) exit 1;; esac',
        'case "$*" in *--prefix*) ;; *) exit 1;; esac',
    )
    assert rc == 0
    assert "install-deps chromium" in out
    assert "--prefix" in calls and "/.local" in calls


def test_ブラウザが落とせない時は止まる(tmp_path):
    rc, calls, _ = _run(tmp_path, 'case "$*" in *"playwright install chromium"*) exit 1;; esac', "")
    assert rc != 0
    assert "npm" not in calls


def test_権限がある時は一度で済む(tmp_path):
    rc, calls, out = _run(tmp_path, "", "")
    assert rc == 0
    assert "--prefix" not in calls and "install-deps" not in out
