import json, requests, sys

with open("/opt/loxberry/config/plugins/myuplink/tokens.json") as f:
    tokens = json.load(f)

with open("/opt/loxberry/config/plugins/myuplink/myuplink.json") as f:
    cfg = json.load(f)

token = tokens.get("access_token")
headers = {
    "Authorization": "Bearer " + token,
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (compatible; LoxBerry-myUplink/1.0; +https://loxberry.de)",
}

resp = requests.get("https://api.myuplink.com/v2/systems/me", headers=headers, timeout=30)
print("Status:", resp.status_code)
print("Body:", resp.text[:2000])
