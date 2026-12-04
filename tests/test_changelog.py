import json
from datetime import datetime, timezone

from rulists.changelog import changelog

NOW = datetime(2026, 12, 5, 2, 31, tzinfo=timezone.utc)


def dist(path, fetched, ipv4=(), ipv6=(), domains=(), checkers=()):
    path.mkdir()
    (path / "manifest.json").write_text(json.dumps({"fetched": fetched}))
    for name, lines in (("ipv4", ipv4), ("ipv6", ipv6), ("domains", domains), ("checkers", checkers)):
        (path / f"{name}.txt").write_text("".join(f"{x}\n" for x in lines))
    return path


def test_diff(tmp_path):
    old = dist(tmp_path / "old", "2026-11-24T15:27Z", ipv4=["192.0.2.0/24", "198.51.100.0/24"],
               domains=["domain:vk.com"], checkers=["full:ip.mail.ru"])
    new = dist(tmp_path / "new", "2026-12-04T03:10Z", ipv4=["192.0.2.0/24", "203.0.113.0/24"],
               ipv6=["2001:db8::/32"], domains=["domain:vk.com"], checkers=["full:ip.mail.ru"])
    assert changelog(old, new, NOW) == """## 2026-12-05T02:31Z

fetched 2026-12-04T03:10Z

ipv4 +1 -1, ipv6 +1 -0, domains +0 -0, checkers +0 -0

### ipv4

```diff
+203.0.113.0/24
-198.51.100.0/24
```

### ipv6

```diff
+2001:db8::/32
```
"""


def test_first_version_and_limit(tmp_path):
    new = dist(tmp_path / "new", "2026-12-04T03:10Z", domains=[f"domain:s{i:02}.ru" for i in range(53)])
    text = changelog(tmp_path / "missing", new, NOW)
    assert text.startswith("## 2026-12-05T02:31Z\n\nfetched 2026-12-04T03:10Z\n\nFirst version.\n\n"
                           "ipv4 +0 -0, ipv6 +0 -0, domains +53 -0,")
    assert "+domain:s49.ru\n```\n\nand 3 more\n" in text
    assert "s50" not in text


def test_no_changes_is_empty(tmp_path):
    old = dist(tmp_path / "old", "2026-12-03T03:10Z", domains=["domain:a.ru"])
    new = dist(tmp_path / "new", "2026-12-04T03:10Z", domains=["domain:a.ru"])
    assert changelog(old, new) == ""


def test_same_fetched_new_heading(tmp_path):
    # domains changed, networks did not: fetched is the same, the heading is the build time
    old = dist(tmp_path / "old", "2026-12-04T03:10Z", domains=["domain:a.ru"])
    new = dist(tmp_path / "new", "2026-12-04T03:10Z", domains=["domain:a.ru", "domain:b.ru"])
    assert changelog(old, new, NOW).startswith("## 2026-12-05T02:31Z\n\nfetched 2026-12-04T03:10Z\n\n")
