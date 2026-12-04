import json
import shutil

import pytest

from rulists.build import build
from test_lint import make

pytestmark = pytest.mark.skipif(not (shutil.which("sing-box") and shutil.which("mihomo")),
                                reason="sing-box and mihomo are needed")
SNAP = {"fetched": "2026-11-24T15:27Z",
        "as": {"AS1": ["192.0.2.0/24", "192.0.2.0/26", "198.51.101.0/24", "2001:db8::/33", "2001:db8:8000::/33"],
               "AS2": ["203.0.113.0/24"]}}
CHECKERS = [
    "match\tvalue\tgroup\tpolicy\tenabled\tevidence",
    "full\tip.mail.ru\tru-checker\tdirect+block\tyes\ts",
    "domain\tmax.ru\tmax\tdirect+block\tyes\ts",
    "domain\tipify.org\tforeign-checker\tdirect-only\tyes\ts",
    "domain\tifconfig.me\tforeign-checker\tdirect-only\tno\ts",
    "full\tapi.max.ru\tmax\tdirect+block\tno\ts",
]


@pytest.fixture
def root(tmp_path):
    r = make(tmp_path / "r", checkers=CHECKERS)
    (r / "snapshot/prefixes.json").write_text(json.dumps(SNAP))
    return r


def text(out, name):
    return (out / name).read_text()


def test_sets(root, tmp_path):
    out = tmp_path / "dist"
    build(root, out)
    # AS1 + 198.51.100.0/24 (yes) - 192.0.2.128/25 (minus); AS2 is off
    assert text(out, "ipv4.txt") == "192.0.2.0/25\n198.51.100.0/23\n"
    assert text(out, "ipv6.txt") == "2001:db8::/32\n"
    assert text(out, "domains.txt") == "full:api.vk.ru\ndomain:sber.ru\ndomain:vk.com\n"
    assert text(out, "checkers.txt") == "full:ip.mail.ru\ndomain:max.ru\n"
    assert text(out, "checkers-direct-only.txt") == "domain:ipify.org\n"
    m = json.loads(text(out, "manifest.json"))
    assert m["fetched"] == "2026-11-24T15:27Z"
    assert m["counts"] == {"ipv4": 2, "ipv6": 1, "domains": 3, "checkers": 2, "checkers-direct-only": 1}
    assert set(m["files"]) == {p.name for p in out.iterdir()} - {"manifest.json"}
    assert json.loads(text(out, "happ-direct.json")) == {
        "DirectSites": ["full:api.vk.ru", "domain:sber.ru", "domain:vk.com", "full:ip.mail.ru", "domain:max.ru"],
        "DirectIp": ["192.0.2.0/25", "198.51.100.0/23", "2001:db8::/32"]}
    assert text(out, "ru-services-domains.yaml") == "payload:\n  - 'api.vk.ru'\n  - '+.sber.ru'\n  - '+.vk.com'\n"


def test_nft_ipset_rsc(root, tmp_path):
    out = tmp_path / "dist"
    build(root, out)
    assert text(out, "ru-services.nft") == """#!/usr/sbin/nft -f
table inet ru_services {
	set ru4 { type ipv4_addr; flags interval; }
	set ru6 { type ipv6_addr; flags interval; }
}
flush set inet ru_services ru4
flush set inet ru_services ru6
add element inet ru_services ru4 {
	192.0.2.0/25,
	198.51.100.0/23
}
add element inet ru_services ru6 {
	2001:db8::/32
}
"""
    assert text(out, "ru-services.ipset") == """create ru-services-v4 hash:net family inet maxelem 65536 -exist
create ru-services-v4-tmp hash:net family inet maxelem 65536 -exist
flush ru-services-v4-tmp
add ru-services-v4-tmp 192.0.2.0/25
add ru-services-v4-tmp 198.51.100.0/23
swap ru-services-v4-tmp ru-services-v4
destroy ru-services-v4-tmp
create ru-services-v6 hash:net family inet6 maxelem 65536 -exist
create ru-services-v6-tmp hash:net family inet6 maxelem 65536 -exist
flush ru-services-v6-tmp
add ru-services-v6-tmp 2001:db8::/32
swap ru-services-v6-tmp ru-services-v6
destroy ru-services-v6-tmp
"""
    assert text(out, "ru-services.rsc") == """/ip firewall address-list
remove [find list=ru-services]
add list=ru-services address=192.0.2.0/25
add list=ru-services address=198.51.100.0/23
/ipv6 firewall address-list
remove [find list=ru-services]
add list=ru-services address=2001:db8::/32
"""


def test_deterministic(root, tmp_path):
    build(root, tmp_path / "a")
    build(root, tmp_path / "b")
    names = sorted(p.name for p in (tmp_path / "a").iterdir())
    assert names == sorted(p.name for p in (tmp_path / "b").iterdir())
    for n in names:
        assert (tmp_path / "a" / n).read_bytes() == (tmp_path / "b" / n).read_bytes(), n


def test_bad_domain_stops_build(root, tmp_path):
    (root / "data/domains/vk.txt").write_text("domain:vk.com\ndomain:bad_name.ru\n")
    with pytest.raises(SystemExit, match="bad_name"):
        build(root, tmp_path / "dist")


def test_out_is_cleared(root, tmp_path):
    out = tmp_path / "dist"
    build(root, out)
    (out / "old.srs").write_text("x")
    (out / "manifest.json.sig").write_text("x")
    build(root, out)
    assert not (out / "old.srs").exists() and not (out / "manifest.json.sig").exists()


def test_foreign_out_dir(root, tmp_path):
    out = tmp_path / "dist"
    out.mkdir()
    (out / "notes.txt").write_text("x")
    with pytest.raises(SystemExit, match="manifest.json"):
        build(root, out)
    assert (out / "notes.txt").exists()
