#!/usr/bin/env python3
import json
import os
import subprocess
import sys
from datetime import datetime


def run_json(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "").strip() or f"command failed: {' '.join(cmd)}")
    return json.loads(proc.stdout)


def main():
    tenant = os.environ.get("WAVE_TENANT", "mihoyo")
    timezone = os.environ.get("BRIEF_TIMEZONE", "Asia/Shanghai")
    today = os.environ.get("TODAY")
    if not today:
        today = subprocess.run(
            ["date", "+%F"],
            capture_output=True,
            text=True,
            check=True,
            env={**os.environ, "TZ": timezone},
        ).stdout.strip()

    result = {
        "ok": False,
        "tenant": tenant,
        "timezone": timezone,
        "today": today,
        "auth_status": None,
        "summary": {},
        "events": [],
        "reason": None,
    }

    try:
        auth = run_json(["wave-cli", "personal", "--tenant", tenant, "auth", "status"])
        current = next((item for item in auth if item.get("tenant") == tenant), None)
        result["auth_status"] = current
        if not current or current.get("status") != "valid":
            result["reason"] = f"未获得日历权限/未获取到日程（tenant={tenant} auth status={current.get('status') if current else 'unknown'}）"
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return

        events_resp = run_json(
            [
                "wave-cli",
                "personal",
                "--tenant",
                tenant,
                "wave",
                "+calendar-events",
                "--start",
                f"{today} 00:00",
                "--end",
                f"{today} 23:59",
                "--time-zone",
                timezone,
                "--limit",
                "50",
            ]
        )
        items = events_resp.get("items") or []
        normalized = []
        for item in items:
            start_dt = (item.get("start_time") or {}).get("datetime") or (item.get("start_time") or {}).get("date") or ""
            end_dt = (item.get("end_time") or {}).get("datetime") or (item.get("end_time") or {}).get("date") or ""
            duration_minutes = None
            if start_dt and end_dt and len(start_dt) >= 16 and len(end_dt) >= 16:
                try:
                    start = datetime.strptime(start_dt, "%Y-%m-%d %H:%M")
                    end = datetime.strptime(end_dt, "%Y-%m-%d %H:%M")
                    duration_minutes = int((end - start).total_seconds() // 60)
                except ValueError:
                    duration_minutes = None
            normalized.append(
                {
                    "title": item.get("title") or "",
                    "start": start_dt,
                    "end": end_dt,
                    "duration_minutes": duration_minutes,
                    "location": item.get("location") or "",
                    "room_names": [room.get("i18n_name", {}).get("zh") or room.get("i18n_name", {}).get("en") for room in (item.get("rooms") or []) if room.get("i18n_name")],
                    "reply_status": item.get("reply_status") or "",
                    "meeting_code": (item.get("meeting_info") or {}).get("meeting_code") or "",
                    "owner_uid": (item.get("owner") or {}).get("uid") or "",
                    "event_type": item.get("event_type") or "",
                    "is_all_day": bool(item.get("is_all_day")),
                }
            )

        result["ok"] = True
        result["events"] = normalized
        result["summary"] = {
            "count": len(normalized),
            "long_meetings": sum(1 for item in normalized if (item.get("duration_minutes") or 0) >= 60),
            "unanswered": sum(1 for item in normalized if item.get("reply_status") == "unanswered"),
        }
    except Exception as exc:
        result["reason"] = f"未获得日历权限/未获取到日程（{str(exc)}）"

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.exit(0)
