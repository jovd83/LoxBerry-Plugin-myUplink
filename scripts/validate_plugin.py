#!/usr/bin/env python3
"""
Structural validation for the myUplink Bridge LoxBerry plugin.
Exits 1 on the first hard failure so a release ZIP is never published from a
broken tree. Run locally or in CI via .github/workflows/validate.yml.
"""

import configparser
import os
import py_compile
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

REQUIRED_FILES = [
    "plugin.cfg",
    "README.md",
    "LICENSE",
    "CHANGELOG.md",
    "postinstall.sh",
    "uninstall.sh",
    "preupgrade.sh",
    "daemon/myuplink.py",
    "system/daemons/plugins/myuplink",
    "webfrontend/htmlauth/index.cgi",
    "webfrontend/htmlauth/oauth_callback.cgi",
    "config/default.json",
    "templates/lang/language_en.ini",
    "templates/lang/language_de.ini",
]

REQUIRED_CFG = {
    "PLUGIN": ["NAME", "TITLE", "FOLDER", "VERSION", "LB_MINIMUM"],
    "AUTHOR": ["NAME", "EMAIL"],
}

PY_FILES = ["daemon/myuplink.py"]
SH_FILES = ["postinstall.sh", "uninstall.sh", "preupgrade.sh",
            "system/daemons/plugins/myuplink"]

errors = []


def check_files():
    for rel in REQUIRED_FILES:
        if not os.path.isfile(os.path.join(ROOT, rel)):
            errors.append("missing required file: %s" % rel)


def check_plugin_cfg():
    path = os.path.join(ROOT, "plugin.cfg")
    if not os.path.isfile(path):
        return
    cp = configparser.ConfigParser(
        comment_prefixes=(";", "#"),
        inline_comment_prefixes=(";",),
    )
    cp.read(path)
    for section, keys in REQUIRED_CFG.items():
        if section not in cp:
            errors.append("plugin.cfg missing section [%s]" % section)
            continue
        for key in keys:
            if not cp[section].get(key, "").strip():
                errors.append("plugin.cfg [%s] missing key %s" % (section, key))


def check_python():
    for rel in PY_FILES:
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            continue
        try:
            py_compile.compile(path, doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append("Python syntax error in %s: %s" % (rel, exc))


def _has_cmd(cmd):
    from shutil import which
    return which(cmd) is not None


def check_shell():
    if not _has_cmd("bash"):
        return
    # Smoke-test bash itself (handles WSL/Git-bash edge cases on Windows).
    probe = subprocess.run(["bash", "-c", "echo ok"], capture_output=True, text=True)
    if probe.returncode != 0 or "ok" not in probe.stdout:
        print("  (Shell syntax check skipped – bash not operational on this platform)")
        return
    for rel in SH_FILES:
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            continue
        res = subprocess.run(["bash", "-n", path], capture_output=True, text=True)
        if res.returncode != 0:
            errors.append("Shell syntax error in %s: %s" % (rel, res.stderr.strip()))


def main():
    check_files()
    check_plugin_cfg()
    check_python()
    check_shell()

    if errors:
        print("VALIDATION FAILED – %d error(s):" % len(errors))
        for e in errors:
            print("  • " + e)
        sys.exit(1)

    print("Validation passed – plugin structure OK")


if __name__ == "__main__":
    main()
