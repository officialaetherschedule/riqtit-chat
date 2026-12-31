#!/usr/bin/env python3
"""Riqtit CI guard: the tree must stay free of Riqtit EE (proprietary) code.

Fails if:
  - the ee/ or apps/meteor/ee/ directories exist, or
  - any file imports one of the removed EE workspace packages by npm name, or
  - any file imports relatively into the removed EE directories.
"""
import json
import os
import re
import sys

EE_NAMES = {
    "@riqtit/abac",
    "@riqtit/authorization-service",
    "@riqtit/account-service",
    "@riqtit/ddp-streamer",
    "@riqtit/federation-matrix",
    "@riqtit/license",
    "@riqtit/media-calls",
    "@riqtit/network-broker",
    "@riqtit/omni-core-ee",
    "@riqtit/omnichannel-services",
    "@riqtit/omnichannel-transcript",
    "@riqtit/pdf-worker",
    "@riqtit/presence",
    "@riqtit/presence-service",
    "@riqtit/queue-worker",
    "@riqtit/xmpp-server",
    "@riqtit/xmpp-server-service",
}
EE_DIRS = ("ee", os.path.join("apps", "meteor", "ee"))
SKIP_DIRS = {".git", "node_modules", ".yarn"}
EE_DIRS_EXIST = [d for d in EE_DIRS if os.path.isdir(d)]

import_re = re.compile(r"""(?:from\s+|import\s+|require\(\s*|import\(\s*)['"]([^'"]+)['"]""")
problems = []


def is_ee(spec, from_file):
    if spec in EE_NAMES or any(spec == n or spec.startswith(n + "/") for n in EE_NAMES):
        return True
    if spec.startswith("."):
        target = os.path.normpath(os.path.join(os.path.dirname(from_file), spec))
        target = target.replace(os.sep, "/")
        if target.startswith("ee/") or target.startswith("apps/meteor/ee/"):
            return True
    return False


for dirpath, dirnames, filenames in os.walk(sys.argv[1] if len(sys.argv) > 1 else "."):
    dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
    for fn in filenames:
        p = os.path.join(dirpath, fn)
        rel = os.path.relpath(p)
        if fn == "package.json":
            try:
                pkg = json.load(open(p))
            except Exception:
                continue
            for section in ("dependencies", "devDependencies", "peerDependencies"):
                for dep in pkg.get(section) or {}:
                    if dep in EE_NAMES:
                        problems.append(f"{rel}: {section} depends on removed EE package {dep}")
            continue
        if not fn.endswith((".ts", ".tsx", ".js", ".jsx", ".mjs", ".mts", ".cjs")):
            continue
        try:
            lines = open(p, encoding="utf-8", errors="replace").read().splitlines()
        except Exception:
            continue
        for i, line in enumerate(lines, 1):
            for m in import_re.finditer(line):
                if is_ee(m.group(1), p):
                    problems.append(f"{rel}:{i}: imports removed EE module '{m.group(1)}'")

for d in EE_DIRS_EXIST:
    problems.append(f"proprietary EE directory present: {d}/")

if problems:
    print(f"EE-CHECK FAILED: {len(problems)} problem(s)")
    for p in problems[:50]:
        print("  " + p)
    sys.exit(1)
print("EE-CHECK OK: no Riqtit EE code or imports found")
