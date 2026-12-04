"""fetch: announced prefixes of on=yes AS rows from RIPEstat into snapshot/prefixes.json."""
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone

from rulists.build import networks
from rulists.lint import AS_COLS, read_tsv

URL = "https://stat.ripe.net/data/announced-prefixes/data.json?resource={}&sourceapp=ru-services-lists"


def http_get(url):
    with urllib.request.urlopen(url, timeout=90) as r:
        return r.read()


def announced(asn, get, pause):
    """Prefixes of one AS; 3 attempts on HTTP 429/5xx and network errors."""
    for attempt in range(3):
        try:
            body = json.loads(get(URL.format(asn)))
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500 or attempt == 2:
                raise
        except OSError:
            if attempt == 2:
                raise
        time.sleep(pause * 2 ** attempt)
    if body.get("status") != "ok":
        raise ValueError(f"status {body.get('status')!r}")
    return sorted({p["prefix"] for p in body["data"]["prefixes"]})


def fetch(root, get=http_get, pause=5, allow_change=False):
    path = root / "snapshot/prefixes.json"
    snap = json.loads(path.read_text(encoding="utf-8"))
    old = snap["as"]
    failing = snap.get("failing", {})  # AS -> first day it stopped answering
    now = datetime.now(timezone.utc)
    today = now.date().isoformat()
    asns = [r["resource"] for _, r in read_tsv(root, "data/as.tsv", AS_COLS, [])
            if r["on"] == "yes" and r["resource"].startswith("AS")]

    def one(asn):
        try:
            prefixes = announced(asn, get, pause)
            if prefixes or not old.get(asn):
                return asn, prefixes, None
            error = "0 prefixes"
        except Exception as e:
            error = repr(e)
        return asn, old.get(asn, []), error

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(one, asns))
    new = {asn: prefixes for asn, prefixes, _ in results}
    failed = [(asn, error) for asn, _, error in results if error]
    new_failing = {asn: failing.get(asn, today) for asn, _ in failed}
    for asn, error in failed:
        print(f"{asn}: {error}; kept {len(new[asn])} prefixes from the previous snapshot, "
              f"failing since {new_failing[asn]}", file=sys.stderr)
    if len(failed) > max(2, len(asns) // 4):
        print(f"{len(failed)} of {len(asns)} AS failed, snapshot not written", file=sys.stderr)
        return 1
    stale = [asn for asn, _ in failed if (now.date() - date.fromisoformat(new_failing[asn])).days > 7]
    if stale:
        print(f"{', '.join(stale)}: no answer for more than 7 days, snapshot not written", file=sys.stderr)
        return 1
    (v4a, v6a), (v4b, v6b) = (networks(root, s) for s in (old, new))
    before, after = (sum(n.num_addresses for n in v4) for v4 in (v4a, v4b))
    before6, after6 = (sum(n.num_addresses >> 80 for n in v6) for v6 in (v6a, v6b))  # in /48
    if not allow_change and not (before * 0.8 <= after <= before * 1.2 and before6 * 0.8 <= after6 <= before6 * 1.2):
        print(f"IPv4 addresses {before} -> {after}, IPv6 /48 {before6} -> {after6}: "
              "changed by more than 20 %, snapshot not written; check and run fetch --allow-change", file=sys.stderr)
        return 1
    if new == old and new_failing == failing:
        print(f"{len(asns)} AS, {len(failed)} failed; prefixes unchanged, snapshot not written")
        return 0
    # unchanged prefixes keep "fetched", so the build and the release stay the same
    fetched = snap["fetched"] if new == old else now.strftime("%Y-%m-%dT%H:%MZ")
    snap = {"as": new, "failing": new_failing, "fetched": fetched}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(snap, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    print(f"{len(asns)} AS, {len(failed)} failed; IPv4 addresses {before} -> {after}")
    return 0
