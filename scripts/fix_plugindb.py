import json, os

db_path = "/opt/loxberry/data/system/plugindatabase.json"
with open(db_path) as f:
    db = json.load(f)

plugins = db.get("plugins", db)
for key, entry in plugins.items():
    if entry.get("name") == "myuplink" or entry.get("folder") == "myuplink":
        print("Found entry key:", key)
        print("  Before author_name:", entry.get("author_name"))
        entry["author_name"] = "jovd83"
        entry["author_email"] = "jochimvandorpe@gmail.com"
        print("  After  author_name:", entry.get("author_name"))

tmp = db_path + ".tmp"
with open(tmp, "w") as f:
    json.dump(db, f, indent=2)
os.replace(tmp, db_path)
print("plugindatabase.json updated")
