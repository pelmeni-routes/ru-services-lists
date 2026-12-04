import json
import subprocess
from pathlib import Path

import pytest

from rulists.lint import lint

REPO = Path(__file__).resolve().parents[1]
AS_HEAD = "resource\torg\tservice\tcategory\ton\treason\tevidence\tchecked"
AS_ROWS = [
    "AS1\tOrg\tService\tvk\tyes\t\tRIPE DB org ORG-A-RIPE; a.ru -> 192.0.2.5\t2026-11-24",
    "AS2\tOrg\tCloud\tcloud\tno\tpublic cloud\tRIPE DB org ORG-B-RIPE\t2026-11-24",
    "198.51.100.0/24\tOrg\tSite\tgov\tyes\t\tb.ru -> 198.51.100.7\t2026-11-24",
    "192.0.2.128/25\tOrg\tCloud\tcloud\tminus\tpublic cloud\tinetnum X\t2026-11-24",
]
CHECKERS = [
    "match\tvalue\tgroup\tpolicy\tenabled\tevidence",
    "full\tip.mail.ru\tru-checker\tdirect+block\tyes\tsource",
    "domain\tipify.org\tforeign-checker\tdirect-only\tno\tsource",
]
DOMAINS = {"vk": "# VK\ndomain:vk.com\nfull:api.vk.ru  # note\n", "bank": "domain:sber.ru\n"}


def make(root, as_rows=AS_ROWS, checkers=CHECKERS, domains=DOMAINS):
    (root / "data/domains").mkdir(parents=True)
    (root / "snapshot").mkdir()
    (root / "data/as.tsv").write_text("\n".join([AS_HEAD] + as_rows) + "\n", encoding="utf-8")
    (root / "data/checkers.tsv").write_text("\n".join(checkers) + "\n", encoding="utf-8")
    for cat, text in domains.items():
        (root / f"data/domains/{cat}.txt").write_text(text, encoding="utf-8")
    snap = {"fetched": "2026-11-24T15:27Z", "as": {"AS1": ["192.0.2.0/24"], "AS2": ["203.0.113.0/24"]}}
    (root / "snapshot/prefixes.json").write_text(json.dumps(snap), encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    return root


def as_row(i, col, value):
    f = AS_ROWS[i].split("\t")
    f["resource org service category on reason evidence checked".split().index(col)] = value
    return AS_ROWS[:i] + ["\t".join(f)] + AS_ROWS[i + 1:]


def checker_row(col, value):
    f = CHECKERS[1].split("\t")
    f["match value group policy enabled evidence".split().index(col)] = value
    return CHECKERS[:1] + ["\t".join(f)] + CHECKERS[2:]


def deny(tmp_path, *lines):
    p = tmp_path / "deny.txt"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_valid_fixture(tmp_path):
    assert lint(make(tmp_path / "r")) == []


def test_real_data():
    assert lint(REPO) == []


@pytest.mark.parametrize("kwargs, where", [
    ({"as_rows": AS_ROWS[:1] + ["AS2\tOrg\tCloud\tcloud\tno\treason\tevidence"]}, "data/as.tsv:3:"),
    ({"checkers": CHECKERS[:1] + ["full\tip.mail.ru\tru-checker\tdirect+block\tyes"]}, "data/checkers.tsv:2:"),
])
def test_column_count(tmp_path, kwargs, where):
    assert [e for e in lint(make(tmp_path, **kwargs)) if e.startswith(where) and "columns" in e]


@pytest.mark.parametrize("kwargs, where", [
    ({"as_rows": as_row(0, "on", "maybe")}, "data/as.tsv:2:"),
    ({"as_rows": as_row(0, "category", "games")}, "data/as.tsv:2:"),
    ({"checkers": checker_row("match", "regexp")}, "data/checkers.tsv:2:"),
    ({"checkers": checker_row("policy", "block")}, "data/checkers.tsv:2:"),
    ({"checkers": checker_row("enabled", "true")}, "data/checkers.tsv:2:"),
])
def test_allowed_values(tmp_path, kwargs, where):
    errors = lint(make(tmp_path, **kwargs))
    assert len(errors) == 1 and errors[0].startswith(where)


@pytest.mark.parametrize("i", [1, 3])
def test_reason_required(tmp_path, i):
    errors = lint(make(tmp_path, as_rows=as_row(i, "reason", "")))
    assert len(errors) == 1 and errors[0].startswith(f"data/as.tsv:{i + 2}:") and "reason" in errors[0]


@pytest.mark.parametrize("value", ["AS12x", "as12", "300.1.1.0/24", "198.51.100.1/24", "vk.com"])
def test_resource(tmp_path, value):
    errors = lint(make(tmp_path, as_rows=as_row(1, "resource", value)))
    assert len(errors) == 1 and errors[0].startswith("data/as.tsv:3:")


def test_duplicate_resource(tmp_path):
    errors = lint(make(tmp_path, as_rows=AS_ROWS + [AS_ROWS[1]]))
    assert len(errors) == 1 and errors[0].startswith("data/as.tsv:6:") and "duplicate" in errors[0]


@pytest.mark.parametrize("i, evidence", [
    (0, "RIPE DB org ORG-A-RIPE; 192.0.2.5 -> AS1"),
    (0, "a.ru -> 192.0.2.0/25"),
    (0, "a.ru -> 2001:db8::1"),
    (0, "a.ru -> 203.0.113.5"),
    (1, "a.ru -> 192.0.2.5"),
    (2, "b.ru -> 198.51.101.7"),
])
def test_evidence_address(tmp_path, i, evidence):
    errors = lint(make(tmp_path, as_rows=as_row(i, "evidence", evidence)))
    assert len(errors) == 1 and errors[0].startswith(f"data/as.tsv:{i + 2}:")


@pytest.mark.parametrize("line", ["vk.ru", "regexp:vk", "domain:Vk.ru", "domain:vk_x.ru", "full:", "domain:ru",
                                  "domain:su", "full:рф"])
def test_domain_syntax(tmp_path, line):
    errors = lint(make(tmp_path, domains={"vk": f"# VK\n{line}  # comment\n"}))
    assert errors == [f"data/domains/vk.txt:2: expected domain:<name> or full:<name>, got {line}"]


@pytest.mark.parametrize("name", ["com.ru", "net.ru", "org.ru", "pp.ru", "msk.ru", "spb.ru", "ru.com"])
def test_public_zone(tmp_path, name):
    errors = lint(make(tmp_path, domains={"vk": f"domain:vk.com\nfull:{name}\n"}))
    assert errors == [f"data/domains/vk.txt:2: {name} is a public zone"]


def test_duplicate_domain(tmp_path):
    errors = lint(make(tmp_path, domains={"bank": "domain:sber.ru\n", "vk": "domain:vk.com\nfull:sber.ru\n"}))
    assert errors == ["data/domains/vk.txt:2: duplicate sber.ru, first in data/domains/bank.txt:1"]


def test_deny_word_and_address(tmp_path):
    root = make(tmp_path / "r")
    (root / "notes.txt").write_text("ok\nsecret-Word here\nhost 203.0.113.9.\n2001:db8::9/64\n", encoding="utf-8")
    (root / "untracked.txt").write_text("secret-word\n", encoding="utf-8")
    subprocess.run(["git", "add", "notes.txt"], cwd=root, check=True)
    errors = lint(root, deny(tmp_path, "secret-word", "203.0.113.9", "2001:db8::9", "203.0.113.90"))
    assert errors == [
        "notes.txt:2: matches deny-file line 1",
        "notes.txt:3: matches deny-file line 2",
        "notes.txt:4: matches deny-file line 3",
    ]


def test_deny_address_inside_set(tmp_path):
    # 192.0.2.10 is in AS1 (yes); 192.0.2.200 is in AS1 but also in the minus row; 203.0.113.1 is in AS2 (no)
    errors = lint(make(tmp_path / "r"), deny(tmp_path, "192.0.2.10", "192.0.2.200", "203.0.113.1", "198.51.100.0/24"))
    assert errors == [
        "data/as.tsv:2: address from deny-file line 1 is inside the set",
        "data/as.tsv:4: matches deny-file line 4",
    ]


@pytest.mark.parametrize("i, value, ok", [
    (2, "198.50.0.0/15", False), (2, "198.51.0.0/16", True),
    (3, "192.0.0.0/15", False), (3, "192.0.0.0/16", True),
    (3, "2001:db0::/28", False), (3, "2001:db8::/29", True), (3, "0.0.0.0/0", False),
])
def test_wide_cidr(tmp_path, i, value, ok):
    errors = lint(make(tmp_path, as_rows=as_row(i, "resource", value)))
    if ok:
        assert errors == []
    else:
        assert len(errors) == 1 and errors[0].startswith(f"data/as.tsv:{i + 2}:") and "wider" in errors[0]


@pytest.mark.parametrize("prefix", ["10.0.0.0/8", "2001:db0::/28"])
def test_wide_snapshot_prefix(tmp_path, prefix):
    root = make(tmp_path)
    snap = {"fetched": "2026-11-24T15:27Z", "as": {"AS1": ["192.0.2.0/24"], "AS2": ["203.0.113.0/24", prefix]}}
    (root / "snapshot/prefixes.json").write_text(json.dumps(snap), encoding="utf-8")
    assert lint(root) == [f"snapshot/prefixes.json: AS2 {prefix} is wider than /16 (IPv4) or /29 (IPv6)"]


@pytest.mark.parametrize("col, value", [
    ("on", "minus"), ("evidence", ""), ("checked", ""), ("checked", "24.11.2026"), ("checked", "2026-11-2"),
])
def test_as_row_fields(tmp_path, col, value):
    errors = lint(make(tmp_path, as_rows=as_row(1, col, value)))
    assert len(errors) == 1 and errors[0].startswith("data/as.tsv:3:")


@pytest.mark.parametrize("col, value", [
    ("value", "ip_mail.ru"), ("value", "ip.mail.ru/x"), ("value", "ru"), ("value", "com.ru"), ("group", "other"),
    ("evidence", ""),
])
def test_checker_fields(tmp_path, col, value):
    errors = lint(make(tmp_path, checkers=checker_row(col, value)))
    assert len(errors) == 1 and errors[0].startswith("data/checkers.tsv:2:")
