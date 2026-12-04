"""Checks of data/ and snapshot/. Each error is "file:line: text"."""
import ipaddress
import json
import re
import subprocess
from pathlib import Path

AS_COLS = "resource org service category on reason evidence checked".split()
CHECKER_COLS = "match value group policy enabled evidence".split()
CATEGORIES = {"app", "bank", "cloud", "gov", "retail", "shield", "vk", "yandex"}
CHECKER_GROUPS = {"foreign-checker", "foreign-geoip", "max", "ru-checker", "ru-stun", "ru-tracker"}
PUBLIC_ZONES = {"com.ru", "net.ru", "org.ru", "pp.ru", "msk.ru", "spb.ru", "ru.com"}  # ru, su, рф fail NAME (no dot)
NAME = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,62}")
ADDR = re.compile(r"(?<![\w.:])(\d{1,3}(?:\.\d{1,3}){3}|[0-9a-fA-F]{0,4}(?::[0-9a-fA-F]{0,4}){2,7})(/\d+)?")
ARROW = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+ -> $")


def read_tsv(root, rel, cols, errors):
    rows = []
    for n, line in enumerate((root / rel).read_text(encoding="utf-8").splitlines(), 1):
        f = line.split("\t")
        if len(f) != len(cols):
            errors.append(f"{rel}:{n}: {len(f)} columns, expected {len(cols)}")
        elif n > 1:
            rows.append((n, dict(zip(cols, f))))
    return rows


def resource_ok(s):
    if re.fullmatch(r"AS\d+", s):
        return True
    try:
        ipaddress.ip_network(s)
        return True
    except ValueError:
        return False


def wide(net):
    return net.prefixlen < (16 if net.version == 4 else 29)


def lint(root: Path, deny: Path | None = None) -> list[str]:
    errors = []
    snap = json.loads((root / "snapshot/prefixes.json").read_text(encoding="utf-8"))["as"]
    for asn, prefixes in sorted(snap.items()):
        errors += [f"snapshot/prefixes.json: {asn} {p} is wider than /16 (IPv4) or /29 (IPv6)"
                   for p in prefixes if wide(ipaddress.ip_network(p))]
    seen, nets = set(), {}  # nets: as.tsv line -> (row, networks of the resource)
    for n, r in read_tsv(root, "data/as.tsv", AS_COLS, errors):
        where = f"data/as.tsv:{n}:"
        if r["on"] not in ("yes", "no", "minus"):
            errors.append(f"{where} on must be yes, no or minus")
        if r["on"] in ("no", "minus") and not r["reason"]:
            errors.append(f"{where} reason is required for on={r['on']}")
        if r["category"] not in CATEGORIES:
            errors.append(f"{where} unknown category {r['category']}")
        if not r["evidence"]:
            errors.append(f"{where} evidence is required")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["checked"]):
            errors.append(f"{where} checked must be YYYY-MM-DD")
        if r["resource"] in seen:
            errors.append(f"{where} duplicate resource {r['resource']}")
        seen.add(r["resource"])
        if not resource_ok(r["resource"]):
            errors.append(f"{where} resource must be AS<number> or a CIDR")
            continue
        if r["on"] == "minus" and r["resource"].startswith("AS"):
            errors.append(f"{where} on=minus is allowed only for a CIDR")
        own = snap.get(r["resource"], []) if r["resource"].startswith("AS") else [r["resource"]]
        nets[n] = (r, [ipaddress.ip_network(p) for p in own])
        if r["on"] in ("yes", "minus") and not r["resource"].startswith("AS") and wide(nets[n][1][0]):
            errors.append(f"{where} {r['resource']} is wider than /16 (IPv4) or /29 (IPv6)")
        for m in ADDR.finditer(r["evidence"]):
            try:
                a = ipaddress.ip_address(m[1])
            except ValueError:
                continue
            if m[2] or not ARROW.search(r["evidence"][:m.start()]):
                errors.append(f"{where} address in evidence must be written as 'domain -> address': {m[0]}")
            elif not any(a in net for net in nets[n][1]):
                errors.append(f"{where} {m[0]} is not announced by {r['resource']} in the snapshot")

    for n, r in read_tsv(root, "data/checkers.tsv", CHECKER_COLS, errors):
        for col, allowed in (("match", ("domain", "full")), ("policy", ("direct+block", "direct-only")),
                             ("enabled", ("yes", "no"))):
            if r[col] not in allowed:
                errors.append(f"data/checkers.tsv:{n}: {col} must be one of {', '.join(allowed)}")
        if not NAME.fullmatch(r["value"]):
            errors.append(f"data/checkers.tsv:{n}: value must be a domain name")
        elif r["value"] in PUBLIC_ZONES:
            errors.append(f"data/checkers.tsv:{n}: {r['value']} is a public zone")
        if r["group"] not in CHECKER_GROUPS:
            errors.append(f"data/checkers.tsv:{n}: unknown group {r['group']}")
        if not r["evidence"]:
            errors.append(f"data/checkers.tsv:{n}: evidence is required")

    first = {}
    for path in sorted((root / "data/domains").glob("*.txt")):
        rel = path.relative_to(root)
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            rule = line.split("#", 1)[0].strip()
            if not rule:
                continue
            kind, _, name = rule.partition(":")
            if kind not in ("domain", "full") or not NAME.fullmatch(name):
                errors.append(f"{rel}:{n}: expected domain:<name> or full:<name>, got {rule}")
            elif name in PUBLIC_ZONES:
                errors.append(f"{rel}:{n}: {name} is a public zone")
            elif name in first:
                errors.append(f"{rel}:{n}: duplicate {name}, first in {first[name]}")
            else:
                first[name] = f"{rel}:{n}"

    if deny:
        errors += check_deny(root, deny, nets)
    return errors


def check_deny(root, deny, nets):
    errors, patterns = [], []
    minus = [net for r, own in nets.values() if r["on"] == "minus" for net in own]
    for i, entry in enumerate(deny.read_text(encoding="utf-8").splitlines(), 1):
        entry = entry.strip()
        if not entry:
            continue
        try:
            a = ipaddress.ip_network(entry, strict=False)
        except ValueError:
            patterns.append((i, re.compile(re.escape(entry), re.IGNORECASE)))
            continue
        patterns.append((i, re.compile(r"(?<![\w.:])" + re.escape(entry) + r"(?![\w:]|\.\d)")))
        if "/" in entry or any(a.network_address in m for m in minus):
            continue
        for n, (r, own) in nets.items():
            if r["on"] == "yes" and any(a.network_address in net for net in own):
                errors.append(f"data/as.tsv:{n}: address from deny-file line {i} is inside the set")
    files = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout
    for f in files.splitlines():
        for n, line in enumerate((root / f).read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            errors += [f"{f}:{n}: matches deny-file line {i}" for i, p in patterns if p.search(line)]
    return errors
