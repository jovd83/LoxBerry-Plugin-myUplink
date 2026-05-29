import json
with open("/opt/loxberry/config/system/general.json") as f:
    d = json.load(f)
m = d.get("Mqtt", {})
print("host:", m.get("Brokeraddress") or m.get("brokerhost"))
print("port:", m.get("Brokerport") or m.get("brokerport"))
print("user:", m.get("Brokeruser") or m.get("brokeruser"))
print("pass:", m.get("Brokerpass") or m.get("brokerpass"))
