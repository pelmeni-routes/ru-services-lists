import json
import re
import urllib.error
from datetime import datetime, timedelta, timezone

import pytest

from rulists.fetch import fetch
from test_lint import AS_HEAD, make

ROWS = [
    "AS1\tOrg\tA\tvk\tyes\t\t\t2026-11-24",
    "AS3\tOrg\tB\tvk\tyes\t\t\t2026-11-24",
    "AS4\tOrg\tC\tvk\tyes\t\t\t2026-11-24",
    "AS2\tOrg\tCloud\tcloud\tno\tpublic cloud\t\t2026-11-24",
]
OLD = {"AS1": ["192.0.2.0/24"], "AS3": ["198.51.100.0/24"], "AS4": ["203.0.113.0/24"]}


def day(n):
    """Date n days ago, UTC."""
    return (datetime.now(timezone.utc) - timedelta(days=n)).date().isoformat()


def ripe(prefixes, status="ok"):
    return json.dumps({"status": status, "data": {"prefixes": [{"prefix": p} for p in prefixes]}}).encode()


def http(answers):
    """Fake GET: answers[asn] is a list of bodies or exceptions, consumed one per call."""
    calls = []

    def get(url):
        asn = re.search(r"resource=(AS\d+)", url)[1]
        calls.append(asn)
        a = answers[asn].pop(0) if len(answers[asn]) > 1 else answers[asn][0]
        if isinstance(a, Exception):
            raise a
        return a
    get.calls = calls
    return get


@pytest.fixture
def root(tmp_path):
    r = make(tmp_path / "r", as_rows=ROWS)
    (r / "snapshot/prefixes.json").write_text(json.dumps({"fetched": f"{day(1)}T15:27Z", "as": OLD}))
    return r


def snapshot(root):
    return json.loads((root / "snapshot/prefixes.json").read_text())


def err500():
    return urllib.error.HTTPError("u", 500, "x", {}, None)


def test_ok(root):
    get = http({"AS1": [ripe(["192.0.2.0/24", "2001:db8::/32", "192.0.2.0/25"])],
                "AS3": [ripe(["198.51.100.0/24"])], "AS4": [ripe(["203.0.113.0/24"])]})
    assert fetch(root, get, pause=0, allow_change=True) == 0  # IPv6: 0 -> 65536 /48
    s = snapshot(root)
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\dZ", s["fetched"])
    assert s["as"] == {"AS1": ["192.0.2.0/24", "192.0.2.0/25", "2001:db8::/32"],
                       "AS3": ["198.51.100.0/24"], "AS4": ["203.0.113.0/24"]}
    assert "AS2" not in get.calls


def test_retry(root):
    get = http({"AS1": [urllib.error.HTTPError("u", 429, "x", {}, None), urllib.error.URLError("down"),
                        ripe(["192.0.2.0/24"])],
                "AS3": [ripe(["198.51.100.0/24"])], "AS4": [ripe(["203.0.113.0/24"])]})
    assert fetch(root, get, pause=0) == 0
    assert get.calls.count("AS1") == 3


@pytest.mark.parametrize("bad", [
    [ripe([], status="error")], [err500()], [urllib.error.URLError("down")], [ripe([])], [b"<html>"],
    [urllib.error.HTTPError("u", 404, "x", {}, None)],
])
def test_one_failure_keeps_old_prefixes(root, bad):
    get = http({"AS1": bad, "AS3": [ripe(["198.51.100.0/24"])], "AS4": [ripe(["203.0.113.0/24"])]})
    assert fetch(root, get, pause=0) == 0
    assert snapshot(root)["as"]["AS1"] == ["192.0.2.0/24"]


@pytest.mark.parametrize("bad", [[ripe([], status="error")], [err500()], [ripe([])]])
def test_too_many_failures(root, bad):
    before = (root / "snapshot/prefixes.json").read_bytes()
    assert fetch(root, http({"AS1": bad, "AS3": bad, "AS4": bad}), pause=0) == 1
    assert (root / "snapshot/prefixes.json").read_bytes() == before


def test_new_as_without_prefixes_is_not_a_failure(root):
    rows = ROWS + [f"AS{i}\tOrg\tN\tvk\tyes\t\t\t2026-11-24" for i in (5, 6, 7)]
    (root / "data/as.tsv").write_text("\n".join([AS_HEAD] + rows) + "\n")
    answers = {"AS1": [ripe(["192.0.2.0/24"])], "AS3": [ripe(["198.51.100.0/24"])], "AS4": [ripe(["203.0.113.0/24"])]}
    answers |= {f"AS{i}": [ripe([])] for i in (5, 6, 7)}
    assert fetch(root, http(answers), pause=0) == 0
    assert snapshot(root)["as"]["AS7"] == []


def test_drop_over_20_percent(root):
    # 3 x /24 = 768 addresses before; AS1 shrinks to /25: 640 (-17 %), to /26: 576 (-25 %)
    before = (root / "snapshot/prefixes.json").read_bytes()
    rest = {"AS3": [ripe(["198.51.100.0/24"])], "AS4": [ripe(["203.0.113.0/24"])]}
    assert fetch(root, http(rest | {"AS1": [ripe(["192.0.2.0/26"])]}), pause=0) == 1
    assert (root / "snapshot/prefixes.json").read_bytes() == before
    assert fetch(root, http(rest | {"AS1": [ripe(["192.0.2.0/25"])]}), pause=0) == 0


def test_drop_with_allow_change(root):
    assert fetch(root, http(answers(AS1=[ripe(["192.0.2.0/26"])])), pause=0, allow_change=True) == 0  # -25 %
    assert snapshot(root)["as"]["AS1"] == ["192.0.2.0/26"]


def test_drop_counts_after_minus(root):
    # without the minus row 192.0.2.128/25: 768 -> 576 (-25 %); with it: 640 -> 576 (-10 %)
    rows = ROWS + ["192.0.2.128/25\tOrg\tCloud\tcloud\tminus\tpublic cloud\t\t2026-11-24"]
    (root / "data/as.tsv").write_text("\n".join([AS_HEAD] + rows) + "\n")
    get = http({"AS1": [ripe(["192.0.2.0/25"])], "AS3": [ripe(["198.51.100.0/24"])],
                "AS4": [ripe(["203.0.113.0/25", "203.0.113.128/26"])]})
    assert fetch(root, get, pause=0) == 0


def answers(**changed):
    return {"AS1": [ripe(OLD["AS1"])], "AS3": [ripe(OLD["AS3"])], "AS4": [ripe(OLD["AS4"])]} | changed


def test_unchanged_keeps_snapshot(root, capsys):
    before = (root / "snapshot/prefixes.json").read_bytes()
    assert fetch(root, http(answers()), pause=0) == 0
    assert (root / "snapshot/prefixes.json").read_bytes() == before
    assert "unchanged" in capsys.readouterr().out


def test_failure_start_keeps_fetched(root, capsys):
    fetched = snapshot(root)["fetched"]
    assert fetch(root, http(answers(AS3=[err500()])), pause=0) == 0
    assert snapshot(root)["failing"] == {"AS3": day(0)} and snapshot(root)["fetched"] == fetched
    assert "AS3" in capsys.readouterr().err
    before = (root / "snapshot/prefixes.json").read_bytes()
    assert fetch(root, http(answers(AS3=[err500()])), pause=0) == 0  # same failure next run: no rewrite
    assert (root / "snapshot/prefixes.json").read_bytes() == before
    assert fetch(root, http(answers()), pause=0) == 0  # answers again
    assert snapshot(root)["failing"] == {} and snapshot(root)["fetched"] == fetched


def test_changed_prefixes_new_fetched(root):
    fetched = snapshot(root)["fetched"]
    assert fetch(root, http(answers(AS1=[ripe(["192.0.2.0/25"])], AS3=[err500()])), pause=0) == 0
    assert snapshot(root)["fetched"] != fetched and snapshot(root)["failing"] == {"AS3": day(0)}


@pytest.mark.parametrize("since, code", [(7, 0), (8, 1)])
def test_fallback_limit(root, capsys, since, code):
    path = root / "snapshot/prefixes.json"
    path.write_text(json.dumps(snapshot(root) | {"failing": {"AS3": day(since)}}))
    before = path.read_bytes()
    assert fetch(root, http(answers(AS1=[ripe(["192.0.2.0/25"])], AS3=[err500()])), pause=0) == code
    assert (path.read_bytes() == before) == bool(code)
    assert "AS3" in capsys.readouterr().err


@pytest.mark.parametrize("extra, allow, code", [
    (["198.18.0.0/25"], False, 0),  # 768 -> 896 addresses, +17 %
    (["198.18.0.0/24"], False, 1),  # 768 -> 1024, +33 %
    (["198.18.0.0/24"], True, 0),
])
def test_ipv4_growth(root, extra, allow, code):
    before = (root / "snapshot/prefixes.json").read_bytes()
    assert fetch(root, http(answers(AS1=[ripe(OLD["AS1"] + extra)])), pause=0, allow_change=allow) == code
    assert ((root / "snapshot/prefixes.json").read_bytes() == before) == bool(code)


V6 = [f"2001:db8:{i}::/48" for i in (0, 2, 4, 6, 8)]  # 5 x /48 that do not merge


@pytest.mark.parametrize("v6, allow, code", [
    (V6 + ["2001:db8:a::/48"], False, 0),  # +20 %
    (V6 + ["2001:db8:a::/48", "2001:db8:c::/48"], False, 1),  # +40 %
    (V6 + ["2001:db8:a::/48", "2001:db8:c::/48"], True, 0),
    (V6[:4], False, 0),  # -20 %
    (V6[:3], False, 1),  # -40 %
    (V6[:3], True, 0),
    (["2001:db8::/46"], False, 0),  # 1 network, 4 x /48: -20 %
])
def test_ipv6_space(root, v6, allow, code):
    path = root / "snapshot/prefixes.json"
    path.write_text(json.dumps(snapshot(root) | {"as": OLD | {"AS1": OLD["AS1"] + V6}}))
    before = path.read_bytes()
    assert fetch(root, http(answers(AS1=[ripe(OLD["AS1"] + v6)])), pause=0, allow_change=allow) == code
    assert (path.read_bytes() == before) == bool(code)
