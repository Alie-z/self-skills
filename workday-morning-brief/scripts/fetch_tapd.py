#!/usr/bin/env python3
import datetime as dt
import json
import os
import urllib.error
import urllib.parse
import urllib.request


DONE = {"done", "closed", "resolved", "completed"}
HIGH_TOKENS = ("high", "高", "紧急", "p0", "p1")


def norm(value):
    return str(value or "").strip()


def parse_date(value):
    raw = norm(value)
    if not raw:
        return None
    raw = raw.split()[0]
    try:
        return dt.date.fromisoformat(raw)
    except ValueError:
        return None


def is_high(priority):
    lowered = norm(priority).lower()
    return any(token in lowered for token in HIGH_TOKENS)


def get_json(token, path, params=None):
    url = "https://api.tapd.cn" + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def main():
    today = os.environ.get("TODAY") or dt.date.today().isoformat()
    token = os.environ.get("TAPD_ACCESS_TOKEN")
    result = {
        "ok": False,
        "today": today,
        "user": None,
        "workspaces": [],
        "summary": {},
        "top_tasks": [],
        "errors": [],
        "reason": None,
    }
    if not token:
        result["reason"] = "未获取到（原因：未配置 TAPD_ACCESS_TOKEN）"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    today_date = dt.date.fromisoformat(today)
    future3 = today_date + dt.timedelta(days=3)

    try:
        user_resp = get_json(token, "/users/info")
        user = user_resp.get("data") or {}
        nick = user.get("nick")
        company_id = user.get("current_company_id")
        result["user"] = {"nick": nick, "company_id": company_id}

        configured_ids = [part.strip() for part in os.environ.get("TAPD_WORKSPACE_IDS", "").split(",") if part.strip()]
        workspaces = []
        if configured_ids:
            workspaces = [{"id": wid, "name": wid, "category": "configured", "status": "configured"} for wid in configured_ids]
        else:
            projects_resp = get_json(
                token,
                "/workspaces/user_participant_projects",
                {"nick": nick or "", "company_id": company_id or ""},
            )
            for item in projects_resp.get("data") or []:
                workspace = item.get("Workspace") or item
                if str(workspace.get("status")) == "normal" and str(workspace.get("category")) != "organization":
                    workspaces.append(
                        {
                            "id": str(workspace.get("id")),
                            "name": workspace.get("name"),
                            "category": workspace.get("category"),
                            "status": workspace.get("status"),
                        }
                    )
        result["workspaces"] = workspaces

        fields = "id,name,owner,status,priority,begin,end,created,modified,completed,workspace_id,workspace_name,creator,developer,effort,progress,iteration_id"
        tasks = []
        for workspace in workspaces:
            wid = str(workspace.get("id") or "")
            if not wid:
                continue
            try:
                page = 1
                while True:
                    task_resp = get_json(
                        token,
                        "/user_oauth/get_user_todo_task",
                        {
                            "workspace_id": wid,
                            "limit": 200,
                            "page": page,
                            "fields": fields,
                            "order": "modified desc",
                        },
                    )
                    rows = task_resp.get("data") or []
                    for item in rows:
                        task = dict(item.get("Task") or item)
                        task["workspace_name"] = task.get("workspace_name") or workspace.get("name")
                        tasks.append(task)
                    if len(rows) < 200:
                        break
                    page += 1
            except Exception as exc:
                result["errors"].append(
                    {
                        "workspace_id": wid,
                        "workspace_name": workspace.get("name"),
                        "error": str(exc),
                    }
                )

        ranked = []
        summary = {
            "total": len(tasks),
            "overdue": 0,
            "due_today": 0,
            "due_soon": 0,
            "high_priority": 0,
            "in_progress": 0,
        }
        for task in tasks:
            status = norm(task.get("status"))
            status_lower = status.lower()
            priority = norm(task.get("priority"))
            begin = task.get("begin")
            end = task.get("end")
            modified = task.get("modified")
            end_date = parse_date(end)
            created_date = parse_date(task.get("created"))
            modified_date = parse_date(modified)

            overdue = bool(end_date and end_date < today_date and status_lower not in DONE)
            due_today = bool(end_date and end_date == today_date)
            due_soon = bool(end_date and today_date < end_date <= future3)
            high = is_high(priority)
            in_progress = status_lower == "progressing"
            touched_today = modified_date == today_date or created_date == today_date

            if overdue:
                summary["overdue"] += 1
            if due_today:
                summary["due_today"] += 1
            if due_soon:
                summary["due_soon"] += 1
            if high:
                summary["high_priority"] += 1
            if in_progress:
                summary["in_progress"] += 1

            score = 0
            if overdue:
                score += 100
            if due_today:
                score += 80
            if high:
                score += 50
            if due_soon:
                score += 30
            if in_progress:
                score += 20
            if touched_today:
                score += 15

            if score > 0:
                ranked.append(
                    {
                        "id": task.get("id"),
                        "name": task.get("name"),
                        "status": status,
                        "priority": priority,
                        "workspace_name": task.get("workspace_name"),
                        "begin": begin,
                        "end": end,
                        "modified": modified,
                        "flags": {
                            "overdue": overdue,
                            "due_today": due_today,
                            "due_soon": due_soon,
                            "high_priority": high,
                            "in_progress": in_progress,
                            "today_touch": touched_today,
                        },
                        "score": score,
                    }
                )

        ranked.sort(key=lambda item: (-item["score"], item.get("modified") or ""))
        result["ok"] = True
        result["summary"] = summary
        result["top_tasks"] = ranked[:8]
    except urllib.error.HTTPError as exc:
        result["reason"] = f"未获取到（HTTP {exc.code}: {exc.read(300).decode('utf-8', 'ignore')})"
    except Exception as exc:
        result["reason"] = f"未获取到（{str(exc)})"

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
