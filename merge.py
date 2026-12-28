import os, sys, urllib.request, yaml
from collections import Counter

SOURCES = [
    ("railgun", os.environ.get("SUB_RAILGUN", "")),
    ("enzonic", os.environ.get("SUB_ENZONIC", "")),
    ("mauerfall", os.environ.get("SUB_MAUERFALL", "")),
]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "clash-verge/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")

proxies, seen, counts = [], set(), Counter()
for prefix, url in SOURCES:
    if not url:
        print(f"skip {prefix}: no url", file=sys.stderr); continue
    try:
        data = yaml.safe_load(fetch(url))
    except Exception as e:
        print(f"fail {prefix}: {type(e).__name__}", file=sys.stderr); continue
    for p in (data or {}).get("proxies") or []:
        if not isinstance(p, dict) or not p.get("server"):
            continue
        key = (p.get("type"), p.get("server"), p.get("port"),
               p.get("uuid") or p.get("password") or "")
        if key in seen:
            continue
        seen.add(key)
        p = dict(p)
        p["name"] = f"{prefix}-{p.get('name','node')}"
        proxies.append(p); counts[prefix] += 1

# local edge lines if present in repo root
if os.path.exists("edge.yaml"):
    try:
        data = yaml.safe_load(open("edge.yaml", encoding="utf-8"))
        for p in (data or {}).get("proxies") or []:
            p = dict(p); p["name"] = f"edge-{p.get('name','node')}"
            proxies.append(p); counts["edge"] += 1
    except Exception as e:
        print(f"edge skip: {type(e).__name__}", file=sys.stderr)

# unique names
names, out = Counter(), []
for p in proxies:
    names[p["name"]] += 1
    if names[p["name"]] > 1:
        p["name"] = f"{p['name']}-{names[p['name']]}"
    out.append(p)

if not out:
    print("no nodes", file=sys.stderr); sys.exit(1)

all_names = [p["name"] for p in out]
LABELS = [("edge", "①自建edge"), ("mauerfall", "②MauerFall免费100G"),
          ("railgun", "③Railgun免费10G"), ("enzonic", "④Enzonic免费100G")]
groups = []
for prefix, label in LABELS:
    members = [n for n in all_names if n.startswith(prefix + "-")]
    if members:
        groups.append({"name": label, "type": "select", "proxies": members})
group_names = [g["name"] for g in groups]
config = {
    "mixed-port": 7890, "allow-lan": False, "mode": "rule",
    "log-level": "info", "ipv6": False,
    "proxies": out,
    "proxy-groups": groups + [
        {"name": "AUTO", "type": "url-test", "proxies": all_names,
         "url": "http://www.gstatic.com/generate_204", "interval": 300, "tolerance": 50},
        {"name": "SELECT", "type": "select", "proxies":group_names +  ["AUTO"] + all_names + ["DIRECT"]},
    ],
    "rules": ["GEOIP,CN,DIRECT", "MATCH,SELECT"],
}
with open("merge.yaml", "w", encoding="utf-8") as f:
    yaml.safe_dump(config, f, allow_unicode=True, sort_keys=False)
print("counts", dict(counts), "total", len(out))
