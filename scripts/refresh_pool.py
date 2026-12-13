#!/usr/bin/env python3
"""Refresh the JP VPN Gate pool files (pool/jp-clean.yaml, pool/jp-backup.yaml).

Runs the upstream build_clash.py (JP, TCP only), then splits the result into
clean nodes and backup nodes using the backup_names reported in its JSON
summary. If the official VPN Gate list cannot be fetched, falls back to a
hash-verified mirror snapshot. On total failure, exits non-zero and leaves
the existing pool files untouched.
"""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
MIRROR_LATEST = "https://raw.githubusercontent.com/GeorgeXie2333/vpngate-list-mirror/main/latest.json"


def run_build(extra_args, out_path):
    cmd = [sys.executable, str(ROOT / "scripts" / "build_clash.py"),
           "--country", "JP", "--tcp-only", "--top-n", "16",
           "--min-main", "6", "--out", str(out_path)] + extra_args
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    sys.stderr.write(proc.stderr)
    if proc.returncode != 0:
        return None
    # stdout is a single JSON summary line
    lines = [l for l in proc.stdout.strip().splitlines() if l.strip()]
    return json.loads(lines[-1])


def fetch_mirror_csv(dest):
    with urllib.request.urlopen(MIRROR_LATEST, timeout=30) as r:
        manifest = json.loads(r.read().decode("utf-8"))
    commit = manifest["data_commit"]
    info = manifest["files"]["data/vpngate.csv"]
    url = f"https://raw.githubusercontent.com/GeorgeXie2333/vpngate-list-mirror/{commit}/data/vpngate.csv"
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != info["sha256"]:
        raise RuntimeError(f"mirror CSV hash mismatch: {digest} != {info['sha256']}")
    dest.write_bytes(data)
    print(f"mirror snapshot fetched_at={manifest.get('fetched_at')} sha256 ok", file=sys.stderr)
    return dest


def split_pool(generated_path, backup_names):
    text = generated_path.read_text()
    proxies = text[text.index("\nproxies:\n") + len("\nproxies:\n"):text.index("\nproxy-groups:")]
    parts = re.split(r"(?m)(?=^  - name: )", proxies.strip("\n") + "\n")
    clean, backup = [], []
    for part in parts:
        if not part.strip():
            continue
        if part.startswith("- name:"):
            part = "  " + part
        m = re.search(r'- name: "([^"]+)"', part)
        name = m.group(1) if m else ""
        (backup if name in backup_names else clean).append(part)
    return clean, backup


def write_pool(path, nodes, label, stamp):
    header = f"# VPN Gate JP {label} pool - auto-generated {stamp}, do not edit manually\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + "proxies:\n" + "".join(nodes))


def main():
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        out = td / "vpngate-jp.yaml"
        summary = run_build([], out)
        if summary is None:
            print("official fetch failed, trying mirror snapshot", file=sys.stderr)
            csv_path = fetch_mirror_csv(td / "vpngate.csv")
            summary = run_build(["--csv", str(csv_path)], out)
        if summary is None:
            print("ERROR: could not generate pool, keeping existing files", file=sys.stderr)
            return 1
        backup_names = set(summary.get("backup_names") or [])
        clean, backup = split_pool(out, backup_names)
        if not clean:
            print("ERROR: no clean nodes, keeping existing files", file=sys.stderr)
            return 1
        if not backup:
            backup = clean  # keep the backup group non-empty
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        write_pool(ROOT / "pool" / "jp-clean.yaml", clean, "clean", stamp)
        write_pool(ROOT / "pool" / "jp-backup.yaml", backup, "backup", stamp)
        print(f"clean={len(clean)} backup={len(backup)} stamp={stamp}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
