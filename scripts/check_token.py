import time, json
t = json.load(open("/opt/loxberry/config/plugins/myuplink/tokens.json"))
exp = t.get("expires_at", 0)
now = int(time.time())
print("expires_at:", exp)
print("now:       ", now)
print("expired:   ", now > exp)
print("seconds left:", exp - now)
