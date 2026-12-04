"""build: all output files from data/ and snapshot/, offline; the same input gives the same bytes."""
import hashlib
import ipaddress
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from rulists.lint import AS_COLS, CHECKER_COLS, NAME, read_tsv


def networks(root, snap_as):
    """(ipv4, ipv6): networks of on=yes rows minus on=minus rows, collapsed and sorted."""
    on = {"yes": [], "minus": []}
    for _, r in read_tsv(root, "data/as.tsv", AS_COLS, []):
        if r["on"] in on:
            res = r["resource"]
            on[r["on"]] += map(ipaddress.ip_network, snap_as.get(res, []) if res.startswith("AS") else [res])
    result = []
    for v in (4, 6):
        nets = list(ipaddress.collapse_addresses(n for n in on["yes"] if n.version == v))
        for m in ipaddress.collapse_addresses(n for n in on["minus"] if n.version == v):
            nets = [p for n in nets if not n.subnet_of(m)
                    for p in (n.address_exclude(m) if m.subnet_of(n) else [n])]
        result.append(list(ipaddress.collapse_addresses(nets)))
    return result


def rule(where, text):
    """'domain:x' / 'full:x' -> (kind, name); anything else stops the build (mihomo would drop it silently)."""
    kind, _, name = text.partition(":")
    if kind not in ("domain", "full") or not NAME.fullmatch(name):
        raise SystemExit(f"{where}: expected domain:<name> or full:<name>, got {text}")
    return kind, name


def ordered(rules):
    return sorted(rules, key=lambda r: (r[1], r[0]))


def domain_rules(root):
    rules = set()
    for path in sorted((root / "data/domains").glob("*.txt")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = line.split("#", 1)[0].strip()
            if line:
                rules.add(rule(f"{path.relative_to(root)}:{n}", line))
    return ordered(rules)


def v2fly(rules):
    return [f"{k}:{n}" for k, n in rules]


def lines(items):
    return "".join(f"{x}\n" for x in items)


def varint(n):
    b = b""
    while n > 0x7F:
        b += bytes([n & 0x7F | 0x80])
        n >>= 7
    return b + bytes([n])


def ld(field, data):  # protobuf length-delimited field
    return varint(field << 3 | 2) + varint(len(data)) + data


def dat(entries, item):
    """GeoIPList / GeoSiteList: entry { country_code = 1; repeated cidr|domain = 2 }."""
    return b"".join(ld(1, ld(1, code.upper().encode()) + b"".join(ld(2, item(x)) for x in xs)) for code, xs in entries)


def geoip_cidr(n):  # CIDR { bytes ip = 1; uint32 prefix = 2 }
    return ld(1, n.network_address.packed) + b"\x10" + varint(n.prefixlen)


def geosite_domain(r):  # Domain { Type type = 1 (2 = Domain, suffix; 3 = Full); string value = 2 }
    return b"\x08" + varint({"domain": 2, "full": 3}[r[0]]) + ld(2, r[1].encode())


def srs_source(rules):
    rule = {}
    for key, kind in (("domain", "full"), ("domain_suffix", "domain")):
        names = [n for k, n in rules if k == kind]
        if names:
            rule[key] = names
    return {"version": 2, "rules": [rule]}


def mihomo_yaml(items):
    return "payload:\n" + "".join(f"  - '{x}'\n" for x in items)


def nft(v4, v6):
    text = ("#!/usr/sbin/nft -f\ntable inet ru_services {\n"
            "\tset ru4 { type ipv4_addr; flags interval; }\n\tset ru6 { type ipv6_addr; flags interval; }\n}\n"
            "flush set inet ru_services ru4\nflush set inet ru_services ru6\n")
    for name, nets in (("ru4", v4), ("ru6", v6)):
        if nets:
            text += f"add element inet ru_services {name} {{\n\t" + ",\n\t".join(map(str, nets)) + "\n}\n"
    return text


def ipset(v4, v6):
    text = ""
    for s, family, nets in (("ru-services-v4", "inet", v4), ("ru-services-v6", "inet6", v6)):
        text += (f"create {s} hash:net family {family} maxelem 65536 -exist\n"
                 f"create {s}-tmp hash:net family {family} maxelem 65536 -exist\nflush {s}-tmp\n"
                 + "".join(f"add {s}-tmp {n}\n" for n in nets) + f"swap {s}-tmp {s}\ndestroy {s}-tmp\n")
    return text


def rsc(v4, v6):
    return "".join(f"{path} firewall address-list\nremove [find list=ru-services]\n"
                   + "".join(f"add list=ru-services address={n}\n" for n in nets)
                   for path, nets in (("/ip", v4), ("/ipv6", v6)))


def build(root: Path, out: Path):
    snap = json.loads((root / "snapshot/prefixes.json").read_text(encoding="utf-8"))
    v4, v6 = networks(root, snap["as"])
    ips = [str(n) for n in v4 + v6]
    doms = domain_rules(root)
    checkers = {"direct+block": set(), "direct-only": set()}
    for n, r in read_tsv(root, "data/checkers.tsv", CHECKER_COLS, []):
        if r["enabled"] == "yes":
            checkers[r["policy"]].add(rule(f"data/checkers.tsv:{n}", f"{r['match']}:{r['value']}"))
    chk, only = ordered(checkers["direct+block"]), ordered(checkers["direct-only"])
    mihomo = [("ipcidr", "ru-services-ip", ips),
              ("domain", "ru-services-domains", [("+." if k == "domain" else "") + n for k, n in doms]),
              ("domain", "ru-checkers", [("+." if k == "domain" else "") + n for k, n in chk])]
    files = {
        "ipv4.txt": lines(v4),
        "ipv6.txt": lines(v6),
        "domains.txt": lines(v2fly(doms)),
        "checkers.txt": lines(v2fly(chk)),
        "checkers-direct-only.txt": lines(v2fly(only)),
        "ru-services.json": json.dumps({"fetched": snap["fetched"], "ipv4": ips[:len(v4)], "ipv6": ips[len(v4):],
                                        "domains": v2fly(doms), "checkers": v2fly(chk),
                                        "checkers-direct-only": v2fly(only)}, indent=1) + "\n",
        "ru-services.nft": nft(v4, v6),
        "ru-services.ipset": ipset(v4, v6),
        "ru-services.rsc": rsc(v4, v6),
        "happ-direct.json": json.dumps({"DirectSites": v2fly(doms + chk), "DirectIp": ips}, indent=1) + "\n",
        "geoip.dat": dat([("ru-services", v4 + v6)], geoip_cidr),
        "geosite.dat": dat([("ru-services", doms), ("ru-checkers", chk)], geosite_domain),
    } | {f"{name}.yaml": mihomo_yaml(items) for _, name, items in mihomo}
    if out.exists() and any(out.iterdir()):
        if not (out / "manifest.json").is_file():
            raise SystemExit(f"{out}: not empty and has no manifest.json, not a build directory")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (out / name).write_bytes(data if isinstance(data, bytes) else data.encode())
    with tempfile.TemporaryDirectory() as tmp:
        for name, source in (("ru-services-ip", {"version": 1, "rules": [{"ip_cidr": ips}]}),
                             ("ru-services-domains", srs_source(doms)), ("ru-checkers", srs_source(chk))):
            src = Path(tmp) / f"{name}.json"
            src.write_text(json.dumps(source), encoding="utf-8")
            subprocess.run(["sing-box", "rule-set", "compile", "-o", out / f"{name}.srs", src],
                           check=True, capture_output=True)
            files[f"{name}.srs"] = None
    for behavior, name, _ in mihomo:
        subprocess.run(["mihomo", "convert-ruleset", behavior, "yaml", out / f"{name}.yaml", out / f"{name}.mrs"],
                       check=True, capture_output=True)
        files[f"{name}.mrs"] = None
    manifest = {
        "fetched": snap["fetched"],
        "counts": {"ipv4": len(v4), "ipv6": len(v6), "domains": len(doms), "checkers": len(chk),
                   "checkers-direct-only": len(only)},
        "files": {name: {"sha256": hashlib.sha256((out / name).read_bytes()).hexdigest(),
                         "size": (out / name).stat().st_size} for name in sorted(files)},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
