#!/usr/bin/env python3
"""data/gone-legacy.tsv: product URLs from the 404 logs that this catalogue never had (the old vian.cz shop: /produkt/<name>-<id>/)
-> the category their words classify into. build.py (redirect_stubs) turns each line into a redirect page to the nearest built
listing, within the same VIAN_REDIRECT_CAP as dead catalogue products. Only confident matches (a strong title phrase) get a line;
the rest stay 404 with the client-side nearest-page suggestions.

    python3 scripts/legacy_gone.py <404-report.json> [...]     # rows: {"path": "/produkt/<slug>/", "kind": "real", "cf_hits": n, ...}

_redirects is no option here: data/redirects.txt already holds the 2 000 static rules Cloudflare allows."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import taxonomy as X  # noqa: E402

APP = Path(__file__).resolve().parent.parent
OUT = APP / "data/gone-legacy.tsv"
SPAM = re.compile(r"casino|kasino|poker|slot|viagra|cialis|porn|xxx|sex|escort|loan|pujck|crypto", re.I)


def main(reports):
    have = {}
    if OUT.exists():
        for l in OUT.read_text().splitlines():
            if l.strip() and not l.startswith("#"):
                s, c = l.split("\t")[:2]
                have[s] = c
    rows = []
    for f in reports:
        rows += json.loads(Path(f).read_text())["rows"]
    rows.sort(key=lambda r: -(r.get("cf_hits") or 0) - 1000 * bool(r.get("gsc")))
    added = skipped = 0
    for r in rows:
        m = re.fullmatch(r"/produkt/([a-z0-9][a-z0-9-]{0,200})/", r["path"])
        if r.get("kind") != "real" or not m or m.group(1) in have or SPAM.search(r["path"]):
            continue
        words = re.sub(r"-\d{5,}$", "", m.group(1)).replace("-", " ")
        cat, strong = X.title_class({"t": words})
        if not cat or cat == X.VETOED or not strong or cat not in X.TREE:
            skipped += 1
            continue
        have[m.group(1)] = cat
        added += 1
    OUT.write_text("# old product URL slug <TAB> category (scripts/legacy_gone.py; build.py writes redirect pages)\n"
                   + "".join(f"{s}\t{c}\n" for s, c in have.items()))
    print(f"{OUT.name}: {len(have)} lines ({added} new, {skipped} without a confident category)")


if __name__ == "__main__":
    main(sys.argv[1:])
