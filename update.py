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
    # name 放到每个节点的第一项，便于阅读和核对
    plist.append({"name": p["name"], **{k: v for k, v in p.items() if k != "name"}})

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

# 用 PyYAML 生成整个文件；列表项也缩进，避免 proxies 字段看起来顶格
class IndentedDumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)

text = yaml.dump(
    cfg,
    Dumper=IndentedDumper,
    allow_unicode=True,
    sort_keys=False,
    default_flow_style=False,
    indent=2,
    width=1000000,
)

# 写文件前先回读校验，校验失败直接报错退出，不提交坏文件
loaded = yaml.safe_load(text)
if not isinstance(loaded, dict):
    raise SystemExit("clash.yaml validation failed: top level is not a mapping")
loaded_proxies = loaded.get("proxies")
if not isinstance(loaded_proxies, list) or len(loaded_proxies) != len(plist):
    raise SystemExit("clash.yaml validation failed: proxies count mismatch")
for p in loaded_proxies:
    if not isinstance(p, dict) or not all(p.get(k) for k in ("name", "type", "server", "port")):
        raise SystemExit(f"clash.yaml validation failed: invalid proxy {p!r}")
if [p["name"] for p in loaded_proxies] != names or len(set(names)) != len(names):
    raise SystemExit("clash.yaml validation failed: proxy names mismatch or duplicated")
groups = {g.get("name"): g for g in loaded.get("proxy-groups") or [] if isinstance(g, dict)}
if groups.get("PROXY", {}).get("proxies") != ["AUTO"] + names:
    raise SystemExit("clash.yaml validation failed: PROXY group mismatch")
if groups.get("AUTO", {}).get("proxies") != names:
    raise SystemExit("clash.yaml validation failed: AUTO group mismatch")
if loaded.get("rules") != ["MATCH,PROXY"]:
    raise SystemExit("clash.yaml validation failed: rules mismatch")

with open("clash.yaml", "w", encoding="utf-8") as f:
    f.write(text)

# 写完后再从文件回读一遍确认
with open("clash.yaml", encoding="utf-8") as f:
    checked = yaml.safe_load(f)
if len(checked.get("proxies") or []) != len(plist):
    raise SystemExit("clash.yaml validation failed: written file count mismatch")
print("validated clash.yaml nodes:", len(plist))
