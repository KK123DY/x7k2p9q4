import urllib.request, urllib.parse, yaml, subprocess, time, os, json, concurrent.futures, gzip

SOURCES = [
    "https://cdn.jsdelivr.net/gh/haiwanai/free-nodes@main/sub.yaml",
    "https://cdn.jsdelivr.net/gh/passionsu-su/free-nodes@main/clash/cn.yaml",
    "https://cdn.jsdelivr.net/gh/passionsu-su/free-nodes@main/clash/fast.yaml",
    "https://cdn.jsdelivr.net/gh/zhuhaiuk/free-nodes@main/clash_config.yaml",
    "https://735754647.github.io/Free-Nodes/clash.yaml",
    "https://radarhub.top/clash.yaml",
]
REGIONS = {
    "香港": ["香港", "HK", "🇭🇰", "Hong Kong"],
    "美国": ["美国", "US", "🇺🇸", "United States", "America"],
    "新加坡": ["新加坡", "SG", "🇸🇬", "Singapore"],
    "德国": ["德国", "DE", "🇩🇪", "Germany", "Frankfurt"],
    "日本": ["日本", "JP", "🇯🇵", "Japan", "Tokyo", "Osaka"],
    "台湾": ["台湾", "TW", "🇹🇼", "Taiwan", "Taipei"],
    "加拿大": ["加拿大", "CA", "🇨🇦", "Canada"],
}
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
        for p in (data or {}).get("proxies") or []:
            key = (p.get("server"), p.get("port"), p.get("type"))
            if key not in seen and p.get("name") and region_of(p["name"]):
                seen.add(key); proxies.append(p)
    except Exception as e:
        print("skip", url, e)
print("fetched:", len(proxies))

names_seen = {}
for p in proxies:
    n = p["name"]
    if n in names_seen:
        names_seen[n] += 1
        p["name"] = f"{n} #{names_seen[n]}"
    else:
        names_seen[n] = 1

MIHOMO_URL = "https://github.com/MetaCubeX/mihomo/releases/download/v1.19.13/mihomo-linux-amd64-v1.19.13.gz"
try:
    req = urllib.request.Request(MIHOMO_URL, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=120).read()
    open("mihomo", "wb").write(gzip.decompress(raw))
    os.chmod("mihomo", 0o755)
except Exception as e:
    print("mihomo download failed", e)

def write_config(path, plist):
    names = [p["name"] for p in plist]
    cfg = {
        "mixed-port": 7890, "allow-lan": False, "mode": "rule", "log-level": "error",
        "external-controller": "127.0.0.1:9090",
        "proxies": plist,
        "proxy-groups": [
            {"name": "PROXY", "type": "select", "proxies": ["AUTO"] + names},
            {"name": "AUTO", "type": "url-test", "url": "http://www.gstatic.com/generate_204", "interval": 300, "proxies": names},
        ],
        "rules": ["MATCH,PROXY"],
    }
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)

tested = []
if os.path.exists("mihomo") and proxies:
    write_config("test.yaml", proxies)
    proc = subprocess.Popen(["./mihomo", "-f", "test.yaml"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(5)
    def delay(p):
        try:
            q = urllib.parse.quote(p["name"], safe="")
            u = f"http://127.0.0.1:9090/proxies/{q}/delay?timeout=5000&url=http://www.gstatic.com/generate_204"
            r = json.load(urllib.request.urlopen(u, timeout=10))
            return (r.get("delay", 99999), p)
        except Exception:
            return (99999, p)
    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as ex:
        results = list(ex.map(delay, proxies))
    alive = [r for r in results if r[0] < 99999]
    print("alive:", len(alive))
    by_region = {r: [] for r in REGIONS}
    for d, p in alive:
        by_region[region_of(p["name"])].append((d, p))
    for r in by_region:
        by_region[r].sort(key=lambda x: x[0])
        by_region[r] = by_region[r][:15]
    def speed(p):
        body = json.dumps({"name": p["name"]}).encode()
        req = urllib.request.Request("http://127.0.0.1:9090/proxies/PROXY", data=body, method="PUT", headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"}))
        for u in ["https://cachefly.cachefly.net/10mb.test", "http://cachefly.cachefly.net/10mb.test", "https://speed.cloudflare.com/__down?bytes=3000000"]:
            try:
                t0 = time.time()
                resp = opener.open(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20)
                data = resp.read(3000000)
                dt = time.time() - t0
                if len(data) > 100000:
                    return len(data) * 8 / dt / 1e6
            except Exception:
                continue
        return 0
    for r, lst in by_region.items():
        scored = []
        for d, p in lst:
            mbps = speed(p)
            score = mbps * 1000 / (d + 50) if mbps else 0
            scored.append((score, mbps, d, p))
            print(r, p["name"], round(mbps, 1), "Mbps", d, "ms")
        scored.sort(key=lambda x: (-x[0], x[2]))
        picked = scored[:5]
        if all(s[1] == 0 for s in picked):
            picked = sorted(scored, key=lambda x: x[2])[:5]
        for score, mbps, d, p in picked:
            p = dict(p)
            p["name"] = f"{r} | {p['name']} | {mbps:.0f}Mbps {d}ms" if mbps else f"{r} | {p['name']} | {d}ms"
            tested.append(p)
        print(r, "picked:", len(picked))
    proc.terminate()

if not tested:
    tested = proxies[:35]

names = [p["name"] for p in tested]
config = {
    "mixed-port": 7890, "allow-lan": False, "mode": "rule", "log-level": "info",
    "proxies": tested,
    "proxy-groups": [
        {"name": "PROXY", "type": "select", "proxies": ["AUTO"] + names},
        {"name": "AUTO", "type": "url-test", "url": "http://www.gstatic.com/generate_204", "interval": 300, "proxies": names},
    ],
    "rules": ["MATCH,PROXY"],
}
with open("clash.yaml", "w", encoding="utf-8") as f:
    yaml.safe_dump(config, f, allow_unicode=True, sort_keys=False)
print("nodes:", len(tested))
