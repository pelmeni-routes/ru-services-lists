"""verify: check a build against manifest.json and read its binary files back into the text lists."""
import hashlib
import ipaddress
import json
import subprocess
import tempfile
from pathlib import Path


def varint(b, i):
    n = shift = 0
    while b[i] > 0x7F:
        n |= (b[i] & 0x7F) << shift
        i, shift = i + 1, shift + 7
    return n | b[i] << shift, i + 1


def fields(b):
    """(field number, int or bytes) of a protobuf message with varint and length-delimited fields."""
    i = 0
    while i < len(b):
        key, i = varint(b, i)
        if key & 7 == 0:
            value, i = varint(b, i)
        else:
            size, i = varint(b, i)
            value, i = b[i:i + size], i + size
        yield key >> 3, value


def dat(path, item):
    """{code: set of items} of a GeoIPList / GeoSiteList file."""
    result = {}
    for _, entry in fields(path.read_bytes()):
        (_, code), *rest = fields(entry)
        result[code.decode()] = {item(dict(fields(x))) for _, x in rest}
    return result


def srs(path):
    with tempfile.TemporaryDirectory() as tmp:
        dec = Path(tmp) / "dec.json"
        subprocess.run(["sing-box", "rule-set", "decompile", "-o", dec, path], check=True, capture_output=True)
        rule = json.loads(dec.read_text(encoding="utf-8"))["rules"][0]
    items = set()
    for key, kind in (("ip_cidr", ""), ("domain", "full:"), ("domain_suffix", "domain:")):
        values = rule.get(key, [])
        items |= {kind + x if kind else str(ipaddress.ip_network(x)) for x in
                  ([values] if isinstance(values, str) else values)}
    return items


def mrs(path, behavior):
    with tempfile.TemporaryDirectory() as tmp:
        txt = Path(tmp) / "back.txt"
        subprocess.run(["mihomo", "convert-ruleset", behavior, "mrs", path, txt], check=True, capture_output=True)
        back = txt.read_text(encoding="utf-8").split()
    if behavior == "ipcidr":
        return {str(ipaddress.ip_network(x)) for x in back}
    return {f"domain:{x[2:]}" if x.startswith("+.") else f"full:{x}" for x in back}


def verify(d: Path, signers=Path("allowed_signers"), require_signature=False) -> list[str]:
    errors = ["manifest.json.sig: missing"] if require_signature and not (d / "manifest.json.sig").exists() else []
    if (d / "manifest.json.sig").exists():
        with open(d / "manifest.json", "rb") as m:
            check = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", signers, "-I", "ru-services-lists",
                                    "-n", "ru-services-lists", "-s", d / "manifest.json.sig"],
                                   stdin=m, capture_output=True)
        if check.returncode:
            errors.append("manifest.json.sig: signature check failed")
    manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    errors += [f"{name}: sha256 does not match manifest.json" for name, f in manifest["files"].items()
               if not (d / name).is_file() or hashlib.sha256((d / name).read_bytes()).hexdigest() != f["sha256"]]
    if errors:
        return errors

    def lines(name):
        return set((d / name).read_text(encoding="utf-8").split())

    ip, doms, chk = lines("ipv4.txt") | lines("ipv6.txt"), lines("domains.txt"), lines("checkers.txt")
    dats = {"geoip.dat": dat(d / "geoip.dat", lambda c: str(ipaddress.ip_network((ipaddress.ip_address(c[1]), c[2])))),
            "geosite.dat": dat(d / "geosite.dat", lambda r: f"{ {2: 'domain', 3: 'full'}[r[1]] }:{r[2].decode()}")}
    checks = []
    for name, want, behavior, dat_name, code in (("ru-services-ip", ip, "ipcidr", "geoip.dat", "RU-SERVICES"),
                                                 ("ru-services-domains", doms, "domain", "geosite.dat", "RU-SERVICES"),
                                                 ("ru-checkers", chk, "domain", "geosite.dat", "RU-CHECKERS")):
        checks += [(f"{name}.srs", srs(d / f"{name}.srs"), want),
                   (f"{name}.mrs", mrs(d / f"{name}.mrs", behavior), want),
                   (f"{dat_name}:{code}", dats[dat_name].get(code, set()), want)]
    return [f"{name}: {len(got - want)} extra, {len(want - got)} missing against the text lists"
            for name, got, want in checks if got != want]
