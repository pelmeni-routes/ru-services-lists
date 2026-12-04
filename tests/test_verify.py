import hashlib
import json
import shutil
import subprocess

import pytest

from rulists.build import build
from rulists.verify import verify
from test_build import root  # noqa: F401  (fixture)

pytestmark = pytest.mark.skipif(not (shutil.which("sing-box") and shutil.which("mihomo")),
                                reason="sing-box and mihomo are needed")


@pytest.fixture
def out(root, tmp_path):  # noqa: F811
    build(root, tmp_path / "dist")
    return tmp_path / "dist"


def test_clean_build(out):
    assert verify(out) == []


def test_changed_bytes(out):
    p = out / "geoip.dat"
    p.write_bytes(p.read_bytes()[:-1])
    assert verify(out) == ["geoip.dat: sha256 does not match manifest.json"]


@pytest.mark.parametrize("name, line, expect", [
    ("ipv4.txt", "203.0.113.0/24", ["ru-services-ip.srs", "ru-services-ip.mrs", "geoip.dat:RU-SERVICES"]),
    ("domains.txt", "domain:ok.ru", ["ru-services-domains.srs", "ru-services-domains.mrs", "geosite.dat:RU-SERVICES"]),
    ("checkers.txt", "full:ya.ru", ["ru-checkers.srs", "ru-checkers.mrs", "geosite.dat:RU-CHECKERS"]),
])
def test_binary_differs_from_text(out, name, line, expect):
    # change a text list and fix its manifest entry: only the round trip of binary files can catch it
    p = out / name
    p.write_text(p.read_text() + line + "\n")
    m = json.loads((out / "manifest.json").read_text())
    m["files"][name] = {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "size": p.stat().st_size}
    (out / "manifest.json").write_text(json.dumps(m))
    assert [e.split(" ")[0] for e in verify(out)] == [f"{x}:" for x in expect]


def keygen(tmp_path, name):
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", tmp_path / name], check=True)
    signers = tmp_path / f"{name}.signers"
    signers.write_text("ru-services-lists " + (tmp_path / f"{name}.pub").read_text())
    return tmp_path / name, signers


def sign(out, key):
    subprocess.run(["ssh-keygen", "-Y", "sign", "-f", key, "-n", "ru-services-lists", out / "manifest.json"],
                   check=True, capture_output=True)


def test_signature(out, tmp_path):
    key, signers = keygen(tmp_path, "key")
    sign(out, key)
    assert verify(out, signers) == []
    m = out / "manifest.json"
    m.write_text(m.read_text().replace('"counts"', '"counts" ', 1))
    assert verify(out, signers) == ["manifest.json.sig: signature check failed"]


def test_signature_of_another_key(out, tmp_path):
    sign(out, keygen(tmp_path, "other")[0])
    assert verify(out, keygen(tmp_path, "key")[1]) == ["manifest.json.sig: signature check failed"]


def test_require_signature(out, tmp_path):
    assert verify(out, require_signature=True) == ["manifest.json.sig: missing"]
    key, signers = keygen(tmp_path, "key")
    sign(out, key)
    assert verify(out, signers, require_signature=True) == []
