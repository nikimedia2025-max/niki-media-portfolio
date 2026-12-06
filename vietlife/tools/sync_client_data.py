#!/usr/bin/env python3
"""Copy PUBLIC game config from shared/game_data into the Godot project (client/data/game_data).

Godot can only package files under res://, so the client keeps a byte-identical copy of the public
subset. Server-only files (anti-abuse rules, secrets) must never be added to PUBLIC_FILES.

Usage:
  python3 tools/sync_client_data.py          # copy
  python3 tools/sync_client_data.py --check  # exit 1 if the client copy is missing or stale
"""
import filecmp
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "shared", "game_data")
DST = os.path.join(ROOT, "client", "data", "game_data")

PUBLIC_FILES = [
    "maps.json", "npcs.json", "props.json", "items.json", "quests.json", "social_classes.json",
    "crops.json", "farm_levels.json", "fish.json", "fishing_rods.json", "professions.json",
    "properties.json", "vehicles.json", "vip.json",
]


def main():
    check = "--check" in sys.argv
    os.makedirs(DST, exist_ok=True)
    stale = []
    for name in PUBLIC_FILES:
        s, d = os.path.join(SRC, name), os.path.join(DST, name)
        if not os.path.exists(d) or not filecmp.cmp(s, d, shallow=False):
            stale.append(name)
            if not check:
                shutil.copyfile(s, d)
    extra = sorted(set(f for f in os.listdir(DST) if f.endswith(".json")) - set(PUBLIC_FILES))
    if check:
        if stale or extra:
            print(f"client game_data out of sync. stale={stale} unexpected={extra}")
            return 1
        print(f"client game_data in sync ({len(PUBLIC_FILES)} files)")
        return 0
    for name in extra:
        os.remove(os.path.join(DST, name))
    print(f"synced {len(stale)} changed file(s); removed {len(extra)} non-public file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
