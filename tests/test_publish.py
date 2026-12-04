import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
ENV = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(cwd, *args):
    return subprocess.run(["git", *map(str, args)], cwd=cwd, env=ENV, check=True,
                          capture_output=True, text=True).stdout.strip()


def publish(cwd, d):
    return subprocess.run(["bash", REPO / "scripts/publish.sh", d], cwd=cwd, env=ENV, capture_output=True, text=True)


@pytest.fixture
def work(tmp_path):
    git(tmp_path, "init", "-q", "--bare", "remote.git")
    git(tmp_path, "init", "-q", "work")
    git(tmp_path / "work", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "src")
    git(tmp_path / "work", "remote", "add", "origin", tmp_path / "remote.git")
    return tmp_path / "work"


def dist(tmp_path, names):
    d = tmp_path / "dist"
    d.mkdir()
    for name in names:
        (d / name).write_text(name)
    return d


def test_publish_once(work, tmp_path):
    d = dist(tmp_path, ["ipv4.txt", "manifest.json", "manifest.json.sig"])
    r = publish(work, d)
    assert r.returncode == 0 and r.stdout.startswith("published"), r.stderr
    remote = tmp_path / "remote.git"
    head = git(remote, "rev-parse", "release")
    assert git(remote, "ls-tree", "--name-only", "release").split() == ["ipv4.txt", "manifest.json", "manifest.json.sig"]
    r = publish(work, d)
    assert r.returncode == 0 and r.stdout.startswith("release unchanged")
    assert git(remote, "rev-parse", "release") == head
    assert git(remote, "ls-tree", "--name-only", "status").split() == ["last-build.txt"]
    assert git(remote, "show", "status:last-build.txt").endswith(git(work, "rev-parse", "HEAD"))


@pytest.mark.parametrize("missing", ["manifest.json", "manifest.json.sig"])
def test_refuses_unsigned(work, tmp_path, missing):
    d = dist(tmp_path, {"ipv4.txt", "manifest.json", "manifest.json.sig"} - {missing})
    r = publish(work, d)
    assert r.returncode == 1 and missing in r.stderr
    assert git(tmp_path / "remote.git", "for-each-ref") == ""
