"""Fetch all parameter names/units from both devices and print a Markdown table."""
import json, requests

with open("/opt/loxberry/config/plugins/myuplink/tokens.json") as f:
    tokens = json.load(f)

headers = {
    "Authorization": "Bearer " + tokens["access_token"],
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (compatible; LoxBerry-myUplink/1.0; +https://loxberry.de)",
}

systems = requests.get("https://api.myuplink.com/v2/systems/me", headers=headers, timeout=30).json()

for system in systems.get("systems", []):
    print("## System:", system["name"])
    for device in system.get("devices", []):
        did = device["id"]
        product = device.get("product", {})
        print("### Device:", product.get("name"), "/", did)
        points = requests.get(
            "https://api.myuplink.com/v2/devices/%s/points" % did,
            headers=headers, timeout=30
        ).json()
        print()
        print("| Parameter ID | Name | Value | Unit | Writable |")
        print("|---|---|---|---|---|")
        for p in sorted(points, key=lambda x: x.get("parameterId", 0)):
            pid  = p.get("parameterId", "")
            name = p.get("parameterName", "")
            val  = p.get("value")
            if val is None:
                val = p.get("strVal", "")
            unit = p.get("parameterUnit", "") or ""
            writable = "yes" if p.get("writable") else ""
            print("| %s | %s | %s | %s | %s |" % (pid, name, val, unit, writable))
        print()
