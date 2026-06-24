#!/usr/bin/env python3
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        message = (proc.stderr or proc.stdout or "").strip() or f"command failed: {' '.join(cmd)}"
        raise RuntimeError(message)
    return proc.stdout


def run_json(cmd):
    return json.loads(run(cmd))


def is_writable_dir(path_str):
    if not path_str:
        return False
    try:
        path = Path(path_str).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path.is_dir() and os.access(path, os.W_OK)
    except Exception:
        return False


def pick_state_dir(preferred=None, candidates=None):
    ordered = []
    if preferred:
        ordered.append(preferred)
    ordered.extend(candidates or [])
    seen = set()
    for candidate in ordered:
        expanded = str(Path(candidate).expanduser())
        if expanded in seen:
            continue
        seen.add(expanded)
        if is_writable_dir(expanded):
            return expanded
    return None


def persist_json(base_dir, filename, payload):
    if not base_dir:
        return None
    try:
        path = Path(base_dir) / filename
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(path)
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--brief-file", required=True)
    parser.add_argument("--target", default="juntao.mei")
    parser.add_argument("--target-type", default="user_id")
    parser.add_argument("--tenant", default=os.environ.get("WAVE_TENANT", "mihoyo"))
    parser.add_argument("--timezone", default=os.environ.get("BRIEF_TIMEZONE", "Asia/Shanghai"))
    parser.add_argument("--state-dir", default=os.environ.get("BRIEF_STATE_DIR", ""))
    parser.add_argument("--dry-run-only", action="store_true")
    args = parser.parse_args()

    brief_path = Path(args.brief_file)
    if not brief_path.is_file() or brief_path.stat().st_size == 0:
        print(
            json.dumps(
                {
                    "send_status": "failed",
                    "failed_step": "validate_brief_file",
                    "msg_id": "",
                    "verified": False,
                    "error": f"brief file missing or empty: {brief_path}",
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1

    today = os.environ.get("TODAY") or subprocess.run(
        ["date", "+%F"],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "TZ": args.timezone},
    ).stdout.strip()
    state_dir = pick_state_dir(
        preferred=args.state_dir,
        candidates=[
            os.environ.get("BRIEF_STATE_DIR", ""),
            os.path.join(os.environ.get("CODEX_HOME", os.path.expanduser("~/.codex")), "automations", "automation", "runtime"),
            os.path.join(os.getcwd(), ".codex-runtime"),
            "/tmp",
            "/private/tmp",
        ],
    )

    body = brief_path.read_text(encoding="utf-8")
    result = {
        "send_status": "failed",
        "msg_id": "",
        "verified": False,
        "receiver": None,
        "lookup": None,
        "state_dir": state_dir,
        "failed_step": None,
        "error": None,
        "auth_recovery_command": None,
        "retry_command": None,
    }

    try:
        try:
            lookup = run_json(
                [
                    "wave-cli",
                    "personal",
                    "--tenant",
                    args.tenant,
                    "wave",
                    "mcp",
                    "search-users",
                    "--args",
                    json.dumps({"keyword": args.target}, ensure_ascii=False),
                ]
            )
            persist_json(state_dir, f"morning_brief_{today}_search_users.json", lookup)
            items = lookup.get("items") or []
            result["lookup"] = items[0] if items else None
        except Exception:
            result["lookup"] = None

        dryrun = run_json(
            [
                "wave-cli",
                "--dry-run",
                "personal",
                "--tenant",
                args.tenant,
                "wave",
                "+send",
                "--target",
                args.target,
                "--target-type",
                args.target_type,
                "--body",
                body,
            ]
        )
        persist_json(state_dir, f"morning_brief_{today}_dryrun.json", dryrun)
        if args.dry_run_only:
            result["send_status"] = "dry_run_only"
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0

        send = run_json(
            [
                "wave-cli",
                "personal",
                "--tenant",
                args.tenant,
                "wave",
                "+send",
                "--target",
                args.target,
                "--target-type",
                args.target_type,
                "--body",
                body,
            ]
        )
        persist_json(state_dir, f"morning_brief_{today}_send.json", send)
        msg_id = send.get("msg_id", "")
        if not msg_id:
            raise RuntimeError("send returned no msg_id")
        result["msg_id"] = msg_id

        verify = run_json(
            [
                "wave-cli",
                "personal",
                "--tenant",
                args.tenant,
                "wave",
                "mcp",
                "batch-get-message-details",
                "--args",
                json.dumps({"msg_ids": [msg_id]}, ensure_ascii=False),
            ]
        )
        persist_json(state_dir, f"morning_brief_{today}_verify.json", verify)
        matched = None
        for item in verify.get("items") or []:
            message = item.get("message") or {}
            if message.get("msg_id") == msg_id:
                matched = item
                break

        result["send_status"] = "success"
        result["verified"] = bool(matched)
        result["receiver"] = (matched or {}).get("receiver")
        if not matched:
            result["failed_step"] = "batch_get_message_details"
            result["error"] = "已返回 msg_id，但验证未通过"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        result["failed_step"] = result["failed_step"] or "send"
        result["error"] = str(exc)
        if "授权已过期" in result["error"] or "auth status=expired" in result["error"] or "expired" in result["error"].lower():
            result["auth_recovery_command"] = f"wave-cli personal auth login --tenant {args.tenant}"
        result["retry_command"] = (
            f'python3 "{Path(__file__).resolve()}" --brief-file "{brief_path}" '
            f'--target "{args.target}" --target-type "{args.target_type}" --tenant "{args.tenant}"'
            + (f' --state-dir "{state_dir}"' if state_dir else "")
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
