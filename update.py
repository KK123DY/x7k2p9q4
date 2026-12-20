import urllib.request, yaml
from collections import Counter

SOURCES = [
    "https://cdn.jsdelivr.net/gh/haiwanai/free-nodes@main/sub.yaml",
    "https://cdn.jsdelivr.net/gh/passionsu-su/free-nodes@main/clash/cn.yaml",
    "https://cdn.jsdelivr.net/gh/passionsu-su/free-nodes@main/clash/fast.yaml",
    "https://cdn.jsdelivr.net/gh/zhuhaiuk/free-nodes@main/clash_config.yaml",
    "https://cdn.jsdelivr.net/gh/735789144/free-node@main/clash.yaml",
    "https://cdn.jsdelivr.net/gh/radarhub/free-nodes@main/clash.yaml",
]
# 排序顺序：香港、日本、台湾、新加坡、美国、德国、加拿大
REGIONS = {
    "香港": ["香港", "HK", "🇭🇰", "Hong Kong"],
    "日本": ["日本", "JP", "🇯🇵", "Japan", "Tokyo", "Osaka"],
    "台湾": ["台湾", "TW", "🇹🇼", "Taiwan", "Taipei"],
    "新加坡": ["新加坡", "SG", "🇸🇬", "Singapore"],
    "美国": ["美国", "US", "🇺🇸", "United States", "America"],
    "德国": ["德国", "DE", "🇩🇪", "Germany", "Frankfurt"],
    "加拿大": ["加拿大", "CA", "🇨🇦", "Canada"],
}
REGION_ORDER = {r: i for i, r in enumerate(REGIONS)}

def region_of(name):
    for r, keys in REGIONS.items():
        if any(k in name for k in keys):
            return r
    return None

proxies, seen = [], set()
for url in SOURCES:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = yaml.safe_load(urllib.request.urlopen(req, timeout=60).read())
        count = 0
        for p in (data or {}).get("proxies") or []:
            if not isinstance(p, dict) or not p.get("name") or not p.get("server") or not p.get("port") or not p.get("type"):
                continue
            region = region_of(str(p["name"]))
            if not region:
                continue
            # 按节点完整内容去重（名称除外），不同凭据的节点全部保留
            key = yaml.safe_dump({k: v for k, v in p.items() if k != "name"}, sort_keys=True, allow_unicode=True)
            if key in seen:
                continue
            seen.add(key)
            p = dict(p)
            p["name"] = f"{region} | {p['name']}"
            proxies.append((region, p))
            count += 1
        print("source:", url, count)
    except Exception as e:
        print("skip", url, e)

# 按区域顺序分组，地区内按协议、名称排序；不测速、不精选，全部保留
proxies.sort(key=lambda x: (REGION_ORDER[x[0]], str(x[1].get("type", "")).lower(), x[1]["name"].lower()))
counts = Counter(r for r, _ in proxies)
for r in REGIONS:
    print(r, counts.get(r, 0))
print("nodes:", len(proxies))

plist = []
names_seen = {}
for _, p in proxies:
    n = p["name"]
    if n in names_seen:
        names_seen[n] += 1
        p["name"] = f"{n} #{names_seen[n]}"
    else:
        names_seen[n] = 1
    plist.append(p)

names = [p["name"] for p in plist]
cfg = {
    "mixed-port": 7890, "allow-lan": False, "mode": "rule", "log-level": "error",
    "external-controller": "127.0.0.1:9090",
    "proxies": plist,
    "proxy-groups": [
        {"name": "PROXY", "type": "select", "proxies": ["AUTO"] + names},
        {"name": "AUTO", "type": "url-test", "url": "http://www.gstatic.com/generate_204", "interval": 300, "tolerance": 50, "proxies": names},
    ],
    "rules": ["MATCH,PROXY"],
}
with open("clash.yaml", "w", encoding="utf-8") as f:
    yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
print("written clash.yaml nodes:", len(plist))
