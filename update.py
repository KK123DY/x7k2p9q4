import urllib.request, urllib.parse, yaml, subprocess, time, os, json, concurrent.futures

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
print("fetched:", len(proxies))

# dedupe names
names_seen = {}
for p in proxies:
    n = p["name"]
    if n in names_seen:
        names_seen[n] += 1
        p["name"] = f"{n} #{names_seen[n]}"
    else:
        names_seen[n] = 1

# download mihomo
MIHOMO_URL = "https://github.com/MetaCubeX/mihomo/releases/download/v1.19.13/mihomo-linux-amd64-v1.19.13.gz"
try:
    req = urllib.request.Request(MIHOMO_URL, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=120).read()
    import gzip
    open("mihomo", "wb").write(gzip.decompress(raw))
    os.chmod("mihomo", 0o755)
except Exception as e:
    print("mihomo download failed", e)

def write_config(path, plist, port=7890, ctrl=9090):
    names = [p["name"] for p in plist]
    cfg = {
        "mixed-port": port, "allow-lan": False, "mode": "rule", "log-level": "error",
        "external-controller": f"127.0.0.1:{ctrl}",
        "proxies": plist,
        "proxy-groups": [
            {"name": "PROXY", "type": "select", "proxies": ["AUTO"] + names},
            {"name": "AUTO", "type": "url-test", "url": "http://www.gstatic.com/generate_204", "interval": 300, "proxies": names},
        ],
        "rules": ["MATCH,PROXY"],
    }
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
    return cfg

tested = proxies
if os.path.exists("mihomo"):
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
    alive = sorted([r for r in results if r[0] < 99999], key=lambda x: x[0])
    print("alive:", len(alive))
    # bandwidth test top 60 by delay: switch PROXY and download 3MB
    top = alive[:60]
    scored = []
    for d, p in top:
        try:
            body = json.dumps({"name": p["name"]}).encode()
            req = urllib.request.Request("http://127.0.0.1:9090/proxies/PROXY", data=body, method="PUT", headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5)
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"}))
            t0 = time.time()
            data = opener.open("https://speed.cloudflare.com/__down?bytes=3000000", timeout=20).read()
            dt = time.time() - t0
            mbps = len(data) * 8 / dt / 1e6
            scored.append((mbps, d, p))
            print(p["name"], round(mbps, 1), "Mbps", d, "ms")
        except Exception as e:
            print("speed fail", p["name"], e)
    proc.terminate()
    if scored:
        scored.sort(key=lambda x: -x[0])
        tested = []
        for mbps, d, p in scored[:50]:
            p = dict(p)
            p["name"] = f"{p['name']} | {mbps:.0f}Mbps"
            tested.append(p)
    elif alive:
        tested = [p for d, p in alive[:80]]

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
