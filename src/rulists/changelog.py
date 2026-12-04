"""changelog: markdown section with the differences between two builds."""
import json
from datetime import datetime, timezone
from pathlib import Path

LISTS = ("ipv4", "ipv6", "domains", "checkers")
LIMIT = 50  # lines per list


def lines(path):
    return set(path.read_text(encoding="utf-8").split()) if path.exists() else set()


def changelog(old: Path, new: Path, now=None) -> str:
    """Section headed by the build time (UTC); fetched changes only with the networks, so it goes below."""
    built = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%MZ")
    fetched = json.loads((new / "manifest.json").read_text(encoding="utf-8"))["fetched"]
    head = [f"## {built}", "", f"fetched {fetched}", ""] + ([] if old.exists() else ["First version.", ""])
    counts, sections = [], []
    for name in LISTS:
        a, b = lines(old / f"{name}.txt"), lines(new / f"{name}.txt")
        counts.append(f"{name} +{len(b - a)} -{len(a - b)}")
        diff = [f"+{x}" for x in sorted(b - a)] + [f"-{x}" for x in sorted(a - b)]
        if diff:
            sections += ["", f"### {name}", "", "```diff", *diff[:LIMIT], "```"]
        if len(diff) > LIMIT:
            sections += ["", f"and {len(diff) - LIMIT} more"]
    if old.exists() and not sections:
        return ""
    return "\n".join(head + [", ".join(counts)] + sections) + "\n"
