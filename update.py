import urllib.request, yaml
SOURCES = [
    "https://cdn.jsdelivr.net/gh/haiwanai/free-nodes@main/sub.yaml",
    "https://cdn.jsdelivr.net/gh/passionsu-su/free-nodes@main/clash/cn.yaml",
    "https://cdn.jsdelivr.net/gh/passionsu-su/free-nodes@main/clash/fast.yaml",
    "https://cdn.jsdelivr.net/gh/zhuhaiuk/free-nodes@main/clash_config.yaml",
    "https://735754647.github.io/Free-Nodes/clash.yaml",
    "https://radarhub.top/clash.yaml",
]
proxies, seen = [], set()
for url in SOURCES:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = yaml.safe_load(urllib.request.urlopen(req, timeout=60).read())
        for p in (data or {}).get("proxies") or []:
            key = (p.get("server"), p.get("port"), p.get("type"))
            if key not in seen and p.get("name"):
                seen.add(key); proxies.append(p)
    except Exception as e:
        print("skip", url, e)
names = [p["name"] for p in proxies]
config = {
    "mixed-port": 7890, "allow-lan": False, "mode": "rule", "log-level": "info",
    "proxies": proxies,
    "proxy-groups": [
        {"name": "PROXY", "type": "select", "proxies": ["AUTO"] + names},
        {"name": "AUTO", "type": "url-test", "url": "http://www.gstatic.com/generate_204", "interval": 300, "proxies": names},
    ],
    "rules": ["MATCH,PROXY"],
}
with open("clash.yaml", "w", encoding="utf-8") as f:
    yaml.safe_dump(config, f, allow_unicode=True, sort_keys=False)
print("nodes:", len(proxies))
