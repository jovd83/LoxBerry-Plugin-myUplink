import json, os

p = "/opt/loxberry/config/system/mqttgateway.json"
with open(p) as f:
    cfg = json.load(f)

subs = cfg.get("subscriptions", [])
for s in subs:
    if s.get("id") == "myuplink":
        print("Before:", s)
        s["id"]   = "myuplink/#"
        s["toMS"] = []
        print("After: ", s)

tmp = p + ".tmp"
with open(tmp, "w") as f:
    json.dump(cfg, f, indent=4)
os.replace(tmp, p)
print("Done")
