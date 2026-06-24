#!/usr/bin/env python3
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path


HOSTS = ("api.tapd.cn", "api.agw.mihoyo.com")


def check_dns(host):
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        return {"ok": True, "addresses": sorted({item[4][0] for item in infos})[:5]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def check_state_dir(path_str):
    path = Path(path_str).expanduser()
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".preflight-write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return {"ok": True, "path": str(path)}
    except Exception as exc:
        return {"ok": False, "path": str(path), "error": str(exc)}


def run_json(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    output = (proc.stdout or proc.stderr or "").strip()
    if proc.returncode != 0:
        return {"ok": False, "returncode": proc.returncode, "error": output[:500]}
    try:
        return {"ok": True, "json": json.loads(proc.stdout)}
    except Exception:
        return {"ok": True, "output": output[:500]}


def main():
    code_home = os.environ.get("CODEX_HOME") or str(Path.home() / ".codex")
    state_dir = os.environ.get("BRIEF_STATE_DIR") or str(Path(code_home) / "automations" / "automation" / "runtime")
    tenant = os.environ.get("WAVE_TENANT", "mihoyo")

    result = {
        "ok": False,
        "cwd": os.getcwd(),
        "state_dir": check_state_dir(state_dir),
        "commands": {
            "python3": shutil.which("python3"),
            "wave-cli": shutil.which("wave-cli"),
        },
        "env": {
            "CODEX_HOME": code_home,
            "BRIEF_STATE_DIR": state_dir,
            "TODAY": os.environ.get("TODAY", ""),
            "TAPD_ACCESS_TOKEN": "set" if os.environ.get("TAPD_ACCESS_TOKEN") else "missing",
        },
        "dns": {host: check_dns(host) for host in HOSTS},
        "wave_auth": None,
        "reason": [],
    }

    if not result["state_dir"]["ok"]:
        result["reason"].append("state_dir_not_writable")
    if not result["commands"]["wave-cli"]:
        result["reason"].append("wave_cli_not_found")
    for host, payload in result["dns"].items():
        if not payload["ok"]:
            result["reason"].append(f"dns_failed:{host}")

    if result["commands"]["wave-cli"]:
        result["wave_auth"] = run_json(["wave-cli", "personal", "--tenant", tenant, "auth", "status"])
        if not result["wave_auth"]["ok"]:
            result["reason"].append("wave_auth_status_failed")

    result["ok"] = not result["reason"]
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
