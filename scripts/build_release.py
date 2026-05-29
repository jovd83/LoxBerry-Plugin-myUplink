#!/usr/bin/env python3
"""
build_release.py – Build an installable LoxBerry plugin ZIP with POSIX paths.

PowerShell's Compress-Archive writes Windows backslash paths inside the ZIP,
which confuses the LoxBerry installer running on Linux. This script uses
Python's zipfile module to write forward-slash paths and excludes __pycache__,
*.pyc, .git*, release/, and scripts/ from the archive.

Usage:
    python scripts/build_release.py
"""

import configparser
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SHIP_ITEMS = [
    "plugin.cfg", "apt", "README.md", "LICENSE", "CHANGELOG.md",
    "postinstall.sh", "uninstall.sh", "preupgrade.sh",
    "daemon", "bin", "config", "webfrontend", "templates", "data", "system",
]

EXCLUDE_PATTERNS = re.compile(
    r"([\\/]__pycache__[\\/]|\.pyc$|\.pyo$|[\\/]\.git|\.DS_Store|Thumbs\.db)"
)


def read_version():
    cp = configparser.ConfigParser(
        comment_prefixes=(";", "#"),
        inline_comment_prefixes=(";",),
    )
    cp.read(os.path.join(ROOT, "plugin.cfg"))
    return cp["PLUGIN"]["VERSION"].strip()


def posix_arcname(abs_path, root):
    """Return the ZIP archive name with forward slashes and no leading separator."""
    rel = os.path.relpath(abs_path, root)
    return rel.replace("\\", "/")


def build_zip(version):
    release_dir = os.path.join(ROOT, "release")
    os.makedirs(release_dir, exist_ok=True)
    zip_path = os.path.join(release_dir, "myuplink_v%s.zip" % version)

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in SHIP_ITEMS:
            src = os.path.join(ROOT, item)
            if not os.path.exists(src):
                continue
            if os.path.isfile(src):
                arc = posix_arcname(src, ROOT)
                if not EXCLUDE_PATTERNS.search(arc):
                    zf.write(src, arc)
            else:
                for dirpath, dirnames, filenames in os.walk(src):
                    # Skip hidden dirs in-place so os.walk doesn't descend into them.
                    dirnames[:] = [
                        d for d in dirnames
                        if not EXCLUDE_PATTERNS.search(d + "/")
                    ]
                    for fname in filenames:
                        fpath = os.path.join(dirpath, fname)
                        arc = posix_arcname(fpath, ROOT)
                        if not EXCLUDE_PATTERNS.search(arc):
                            zf.write(fpath, arc)

    print("Built: %s" % zip_path)
    return zip_path


def verify_zip(zip_path):
    """Print a quick manifest so CI can eyeball the archive."""
    with zipfile.ZipFile(zip_path) as zf:
        entries = sorted(zf.namelist())
    print("Contents (%d entries):" % len(entries))
    for e in entries:
        print("  " + e)
    assert "plugin.cfg" in entries, "plugin.cfg missing from ZIP root"
    assert any(e.startswith("daemon/") for e in entries), "daemon/ missing"
    print("ZIP structure OK")


if __name__ == "__main__":
    version = read_version()
    zip_path = build_zip(version)
    verify_zip(zip_path)
