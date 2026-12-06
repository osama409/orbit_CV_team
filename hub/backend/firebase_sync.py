"""
Firebase Realtime Database Bidirectional Cloud Sync for ORBIT CV Command Hub.
Uses Firebase RTDB HTTPS REST API (zero extra dependencies, works with requests).
Allows all 7 CV team members + Eng. Asmaa Ibrahim to run the desktop/local app
on their own laptops while staying synced via one shared Firebase URL.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

import requests

from .db import DB_DIR, get_connection, utc_now

CONFIG_PATH = Path(os.environ.get("ORBIT_FIREBASE_CONFIG_PATH", str(DB_DIR / "firebase_config.json")))
_SYNC_LOCK = threading.Lock()


def normalize_firebase_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if not url:
        return ""
    if not url.startswith("http://") and not url.startswith("https://"):
        url = "https://" + url
    url = url.rstrip("/")
    for suffix in ("/orbit_hub.json", ".json", "/orbit_hub"):
        if url.endswith(suffix):
            url = url[: -len(suffix)].rstrip("/")
    return url


def load_firebase_config() -> dict[str, Any]:
    env_url = normalize_firebase_url(os.environ.get("FIREBASE_DB_URL", ""))
    cfg: dict[str, Any] = {
        "database_url": env_url,
        "auto_sync": True,
        "last_sync_at": "",
        "last_error": "",
    }
    if CONFIG_PATH.exists():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if not env_url and saved.get("database_url"):
                cfg["database_url"] = normalize_firebase_url(saved["database_url"])
            if "auto_sync" in saved:
                cfg["auto_sync"] = bool(saved["auto_sync"])
            cfg["last_sync_at"] = saved.get("last_sync_at", "")
            cfg["last_error"] = saved.get("last_error", "")
        except Exception:
            pass
    return cfg


def save_firebase_config(database_url: str, auto_sync: bool = True, last_sync_at: str = "", last_error: str = "") -> dict[str, Any]:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    cfg = {
        "database_url": normalize_firebase_url(database_url),
        "auto_sync": bool(auto_sync),
        "last_sync_at": last_sync_at,
        "last_error": last_error,
    }
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg


def _safe_fb_key(raw: str) -> str:
    """Firebase RTDB keys cannot contain ., $, #, [, ], /."""
    return (
        raw.replace(".", "_dot_")
        .replace("@", "_at_")
        .replace("#", "_hash_")
        .replace("$", "_dlr_")
        .replace("[", "_")
        .replace("]", "_")
        .replace("/", "_")
    )


def _http_get_json(url: str) -> dict | None:
    resp = requests.get(url, timeout=12)
    if resp.status_code == 401 or resp.status_code == 403:
        raise RuntimeError(
            "Firebase رفض الاتصال (Permission Denied). تأكد من تعديل Rules في Realtime Database لتكون read: true و write: true."
        )
    if resp.status_code == 404:
        raise RuntimeError("رابط Firebase غير صحيح (404). تأكد من نسخ رابط Realtime Database بالكامل.")
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, dict) else {}


def _http_patch_json(url: str, payload: dict[str, Any]) -> None:
    if not payload:
        return
    resp = requests.patch(url, json=payload, timeout=15)
    if resp.status_code == 401 or resp.status_code == 403:
        raise RuntimeError(
            "Firebase رفض الكتابة (Permission Denied). تأكد من أن Rules تسمح بالكتابة (write: true)."
        )
    resp.raise_for_status()


def test_firebase_connection(database_url: str) -> str:
    clean = normalize_firebase_url(database_url)
    if not clean:
        raise ValueError("من فضلك أدخل رابط Firebase Realtime Database.")
    _http_get_json(f"{clean}/orbit_hub/meta.json")
    return clean


def sync_with_firebase(database_url: str | None = None) -> dict[str, Any]:
    """
    Performs a safe bidirectional merge between the local SQLite database
    and Firebase Realtime Database (/orbit_hub).
    """
    cfg = load_firebase_config()
    base_url = normalize_firebase_url(database_url or cfg["database_url"])
    if not base_url:
        return {"synced": False, "configured": False, "message": "لم يتم ضبط رابط Firebase بعد."}

    with _SYNC_LOCK:
        conn = get_connection()
        try:
            remote = _http_get_json(f"{base_url}/orbit_hub.json") or {}

            # Lookup maps for natural cross-device identity
            users = conn.execute("SELECT id, email FROM users").fetchall()
            uid_to_email = {u["id"]: u["email"] for u in users}
            email_to_uid = {u["email"].lower(): u["id"] for u in users}

            topics = conn.execute(
                """
                SELECT rt.id, rt.sort_order, rm.module_code
                FROM roadmap_topics rt
                JOIN roadmap_modules rm ON rm.id = rt.module_id
                """
            ).fetchall()
            tid_to_key = {t["id"]: f"{t['module_code']}__t{t['sort_order']}" for t in topics}
            key_to_tid = {f"{t['module_code']}__t{t['sort_order']}": t["id"] for t in topics}

            tasks = conn.execute("SELECT id, code FROM project_tasks").fetchall()
            task_id_to_code = {t["id"]: t["code"] for t in tasks}
            code_to_task_id = {t["code"]: t["id"] for t in tasks}

            # ------------------------------------------------------------------
            # 1. Roadmap Topic Progress (merge by updated_at & reviewed_at)
            # ------------------------------------------------------------------
            remote_tp: dict[str, dict] = remote.get("topic_progress") or {}
            local_tp_rows = conn.execute("SELECT * FROM member_topic_progress").fetchall()
            local_tp_map: dict[str, Any] = {}
            for r in local_tp_rows:
                email = uid_to_email.get(r["user_id"])
                t_key = tid_to_key.get(r["topic_id"])
                if email and t_key:
                    fb_k = _safe_fb_key(f"{email}__{t_key}")
                    local_tp_map[fb_k] = r

            push_tp: dict[str, Any] = {}
            all_tp_keys = set(local_tp_map.keys()) | set(remote_tp.keys())
            for fb_k in all_tp_keys:
                loc = local_tp_map.get(fb_k)
                rem = remote_tp.get(fb_k)

                if loc and not rem:
                    # Only push non-default or updated records to keep Firebase super compact
                    if loc["status"] != "not_started" or loc["submission_link"] or loc["review_status"] != "none" or loc["instructor_feedback"]:
                        push_tp[fb_k] = {
                            "user_email": uid_to_email[loc["user_id"]],
                            "topic_key": tid_to_key[loc["topic_id"]],
                            "status": loc["status"],
                            "submission_link": loc["submission_link"],
                            "submission_note": loc["submission_note"],
                            "review_status": loc["review_status"],
                            "instructor_feedback": loc["instructor_feedback"],
                            "updated_at": loc["updated_at"],
                            "reviewed_at": loc["reviewed_at"] or "",
                        }
                elif rem and not loc:
                    uid = email_to_uid.get((rem.get("user_email") or "").lower())
                    tid = key_to_tid.get(rem.get("topic_key") or "")
                    if uid and tid:
                        conn.execute(
                            """
                            INSERT INTO member_topic_progress (
                                user_id, topic_id, status, submission_link, submission_note,
                                review_status, instructor_feedback, updated_at, reviewed_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                uid, tid,
                                rem.get("status", "not_started"),
                                rem.get("submission_link", ""),
                                rem.get("submission_note", ""),
                                rem.get("review_status", "none"),
                                rem.get("instructor_feedback", ""),
                                rem.get("updated_at", utc_now()),
                                rem.get("reviewed_at", ""),
                            ),
                        )
                elif loc and rem:
                    loc_upd = loc["updated_at"] or ""
                    rem_upd = rem.get("updated_at") or ""
                    loc_rev = loc["reviewed_at"] or ""
                    rem_rev = rem.get("reviewed_at") or ""

                    new_status = loc["status"]
                    new_link = loc["submission_link"]
                    new_note = loc["submission_note"]
                    new_upd = loc_upd
                    if rem_upd > loc_upd:
                        new_status = rem.get("status", loc["status"])
                        new_link = rem.get("submission_link", loc["submission_link"])
                        new_note = rem.get("submission_note", loc["submission_note"])
                        new_upd = rem_upd

                    new_rev_st = loc["review_status"]
                    new_fb = loc["instructor_feedback"]
                    new_rev_at = loc_rev
                    if rem_rev > loc_rev or (not loc_rev and rem.get("review_status", "none") != "none"):
                        new_rev_st = rem.get("review_status", loc["review_status"])
                        new_fb = rem.get("instructor_feedback", loc["instructor_feedback"])
                        new_rev_at = rem_rev

                    if (
                        new_status != loc["status"]
                        or new_link != loc["submission_link"]
                        or new_note != loc["submission_note"]
                        or new_rev_st != loc["review_status"]
                        or new_fb != loc["instructor_feedback"]
                    ):
                        conn.execute(
                            """
                            UPDATE member_topic_progress
                            SET status = ?, submission_link = ?, submission_note = ?,
                                review_status = ?, instructor_feedback = ?, updated_at = ?, reviewed_at = ?
                            WHERE id = ?
                            """,
                            (new_status, new_link, new_note, new_rev_st, new_fb, new_upd, new_rev_at, loc["id"]),
                        )

                    if (
                        new_status != rem.get("status")
                        or new_link != rem.get("submission_link")
                        or new_note != rem.get("submission_note")
                        or new_rev_st != rem.get("review_status")
                        or new_fb != rem.get("instructor_feedback")
                    ):
                        push_tp[fb_k] = {
                            "user_email": uid_to_email[loc["user_id"]],
                            "topic_key": tid_to_key[loc["topic_id"]],
                            "status": new_status,
                            "submission_link": new_link,
                            "submission_note": new_note,
                            "review_status": new_rev_st,
                            "instructor_feedback": new_fb,
                            "updated_at": new_upd,
                            "reviewed_at": new_rev_at,
                        }

            # ------------------------------------------------------------------
            # 2. Project Tasks Progress (merge by updated_at using Step code)
            # ------------------------------------------------------------------
            remote_tasks: dict[str, dict] = remote.get("project_tasks") or {}
            local_task_rows = conn.execute("SELECT * FROM project_tasks").fetchall()
            push_tasks: dict[str, Any] = {}
            for lt in local_task_rows:
                fb_k = _safe_fb_key(lt["code"])
                rt = remote_tasks.get(fb_k)
                if not rt:
                    if lt["status"] != "todo" or lt["progress_pct"] > 0:
                        push_tasks[fb_k] = {
                            "code": lt["code"],
                            "status": lt["status"],
                            "progress_pct": int(lt["progress_pct"]),
                            "updated_at": lt["updated_at"],
                        }
                else:
                    loc_upd = lt["updated_at"] or ""
                    rem_upd = rt.get("updated_at") or ""
                    if rem_upd > loc_upd:
                        conn.execute(
                            "UPDATE project_tasks SET status = ?, progress_pct = ?, updated_at = ? WHERE id = ?",
                            (rt.get("status", lt["status"]), int(rt.get("progress_pct", lt["progress_pct"])), rem_upd, lt["id"]),
                        )
                    elif loc_upd > rem_upd and (
                        lt["status"] != rt.get("status") or int(lt["progress_pct"]) != int(rt.get("progress_pct", 0))
                    ):
                        push_tasks[fb_k] = {
                            "code": lt["code"],
                            "status": lt["status"],
                            "progress_pct": int(lt["progress_pct"]),
                            "updated_at": loc_upd,
                        }

            # ------------------------------------------------------------------
            # 3. Task Link Submissions (union by sync_uid + review sync)
            # ------------------------------------------------------------------
            remote_subs: dict[str, dict] = remote.get("task_submissions") or {}
            local_subs = conn.execute("SELECT * FROM task_submissions").fetchall()
            local_sub_map = {s["sync_uid"]: s for s in local_subs if s["sync_uid"]}
            push_subs: dict[str, Any] = {}

            for suid, ls in local_sub_map.items():
                rs = remote_subs.get(suid)
                t_code = task_id_to_code.get(ls["task_id"])
                u_email = uid_to_email.get(ls["user_id"])
                if not t_code or not u_email:
                    continue
                if not rs:
                    push_subs[suid] = {
                        "sync_uid": suid,
                        "task_code": t_code,
                        "user_email": u_email,
                        "link_url": ls["link_url"],
                        "link_type": ls["link_type"],
                        "note": ls["note"],
                        "review_status": ls["review_status"],
                        "instructor_comment": ls["instructor_comment"],
                        "created_at": ls["created_at"],
                        "reviewed_at": ls["reviewed_at"] or "",
                    }
                else:
                    loc_rev = ls["reviewed_at"] or ""
                    rem_rev = rs.get("reviewed_at") or ""
                    if rem_rev > loc_rev:
                        conn.execute(
                            "UPDATE task_submissions SET review_status = ?, instructor_comment = ?, reviewed_at = ? WHERE id = ?",
                            (rs.get("review_status", ls["review_status"]), rs.get("instructor_comment", ""), rem_rev, ls["id"]),
                        )
                    elif loc_rev > rem_rev:
                        push_subs[suid] = {
                            "sync_uid": suid,
                            "task_code": t_code,
                            "user_email": u_email,
                            "link_url": ls["link_url"],
                            "link_type": ls["link_type"],
                            "note": ls["note"],
                            "review_status": ls["review_status"],
                            "instructor_comment": ls["instructor_comment"],
                            "created_at": ls["created_at"],
                            "reviewed_at": loc_rev,
                        }

            for suid, rs in remote_subs.items():
                if suid not in local_sub_map:
                    tid = code_to_task_id.get(rs.get("task_code", ""))
                    uid = email_to_uid.get((rs.get("user_email") or "").lower())
                    if tid and uid:
                        conn.execute(
                            """
                            INSERT INTO task_submissions (
                                sync_uid, task_id, user_id, link_url, link_type, note,
                                review_status, instructor_comment, created_at, reviewed_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                suid, tid, uid, rs.get("link_url", ""), rs.get("link_type", "github"),
                                rs.get("note", ""), rs.get("review_status", "pending"),
                                rs.get("instructor_comment", ""), rs.get("created_at", utc_now()),
                                rs.get("reviewed_at", ""),
                            ),
                        )

            # ------------------------------------------------------------------
            # 4. Comments (append-only union by sync_uid)
            # ------------------------------------------------------------------
            remote_cmts: dict[str, dict] = remote.get("comments") or {}
            local_cmts = conn.execute("SELECT * FROM comments").fetchall()
            local_cmt_map = {c["sync_uid"]: c for c in local_cmts if c["sync_uid"]}
            push_cmts: dict[str, Any] = {}

            for suid, lc in local_cmt_map.items():
                if suid not in remote_cmts:
                    author_email = uid_to_email.get(lc["author_id"])
                    subj_email = uid_to_email.get(lc["subject_user_id"]) if lc["subject_user_id"] else None
                    t_key = (
                        task_id_to_code.get(lc["target_id"])
                        if lc["target_type"] == "task"
                        else tid_to_key.get(lc["target_id"])
                    )
                    if author_email and t_key:
                        push_cmts[suid] = {
                            "sync_uid": suid,
                            "target_type": lc["target_type"],
                            "target_key": t_key,
                            "subject_email": subj_email,
                            "author_email": author_email,
                            "body": lc["body"],
                            "created_at": lc["created_at"],
                        }

            for suid, rc in remote_cmts.items():
                if suid not in local_cmt_map:
                    author_id = email_to_uid.get((rc.get("author_email") or "").lower())
                    subj_id = email_to_uid.get((rc.get("subject_email") or "").lower()) if rc.get("subject_email") else None
                    t_type = rc.get("target_type", "task")
                    t_key = rc.get("target_key", "")
                    t_id = code_to_task_id.get(t_key) if t_type == "task" else key_to_tid.get(t_key)
                    if author_id and t_id:
                        conn.execute(
                            """
                            INSERT INTO comments (sync_uid, target_type, target_id, subject_user_id, author_id, body, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            (suid, t_type, t_id, subj_id, author_id, rc.get("body", ""), rc.get("created_at", utc_now())),
                        )

            # ------------------------------------------------------------------
            # 5. Direct Messages (append-only union by sync_uid)
            # ------------------------------------------------------------------
            remote_msgs: dict[str, dict] = remote.get("direct_messages") or {}
            local_msgs = conn.execute("SELECT * FROM direct_messages").fetchall()
            local_msg_map = {m["sync_uid"]: m for m in local_msgs if m["sync_uid"]}
            push_msgs: dict[str, Any] = {}

            for suid, lm in local_msg_map.items():
                if suid not in remote_msgs:
                    s_email = uid_to_email.get(lm["sender_id"])
                    r_email = uid_to_email.get(lm["recipient_id"])
                    if s_email and r_email:
                        push_msgs[suid] = {
                            "sync_uid": suid,
                            "sender_email": s_email,
                            "recipient_email": r_email,
                            "body": lm["body"],
                            "created_at": lm["created_at"],
                        }

            for suid, rm in remote_msgs.items():
                if suid not in local_msg_map:
                    sid = email_to_uid.get((rm.get("sender_email") or "").lower())
                    rid = email_to_uid.get((rm.get("recipient_email") or "").lower())
                    if sid and rid:
                        conn.execute(
                            """
                            INSERT INTO direct_messages (sync_uid, sender_id, recipient_id, body, is_read, created_at)
                            VALUES (?, ?, ?, ?, 0, ?)
                            """,
                            (suid, sid, rid, rm.get("body", ""), rm.get("created_at", utc_now())),
                        )

            # ------------------------------------------------------------------
            # 6. Announcements (append-only union by sync_uid)
            # ------------------------------------------------------------------
            remote_anns: dict[str, dict] = remote.get("announcements") or {}
            local_anns = conn.execute("SELECT * FROM announcements").fetchall()
            local_ann_map = {a["sync_uid"]: a for a in local_anns if a["sync_uid"]}
            push_anns: dict[str, Any] = {}

            for suid, la in local_ann_map.items():
                if suid not in remote_anns:
                    a_email = uid_to_email.get(la["author_id"])
                    if a_email:
                        push_anns[suid] = {
                            "sync_uid": suid,
                            "author_email": a_email,
                            "title": la["title"],
                            "body": la["body"],
                            "priority": la["priority"],
                            "created_at": la["created_at"],
                        }

            for suid, ra in remote_anns.items():
                if suid not in local_ann_map:
                    aid = email_to_uid.get((ra.get("author_email") or "").lower())
                    if aid:
                        conn.execute(
                            """
                            INSERT INTO announcements (sync_uid, author_id, title, body, priority, created_at)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (suid, aid, ra.get("title", ""), ra.get("body", ""), ra.get("priority", "normal"), ra.get("created_at", utc_now())),
                        )

            conn.commit()

            # Push changes safely per collection via PATCH so concurrent devices never erase each other
            if push_tp:
                _http_patch_json(f"{base_url}/orbit_hub/topic_progress.json", push_tp)
            if push_tasks:
                _http_patch_json(f"{base_url}/orbit_hub/project_tasks.json", push_tasks)
            if push_subs:
                _http_patch_json(f"{base_url}/orbit_hub/task_submissions.json", push_subs)
            if push_cmts:
                _http_patch_json(f"{base_url}/orbit_hub/comments.json", push_cmts)
            if push_msgs:
                _http_patch_json(f"{base_url}/orbit_hub/direct_messages.json", push_msgs)
            if push_anns:
                _http_patch_json(f"{base_url}/orbit_hub/announcements.json", push_anns)

            now = utc_now()
            _http_patch_json(f"{base_url}/orbit_hub/meta.json", {"last_sync_at": now, "version": "unified-1.0"})
            save_firebase_config(base_url, cfg.get("auto_sync", True), last_sync_at=now, last_error="")

            return {
                "synced": True,
                "configured": True,
                "database_url": base_url,
                "last_sync_at": now,
                "pushed_counts": {
                    "topic_progress": len(push_tp),
                    "project_tasks": len(push_tasks),
                    "submissions": len(push_subs),
                    "comments": len(push_cmts),
                    "messages": len(push_msgs),
                    "announcements": len(push_anns),
                },
            }
        except Exception as exc:
            err_msg = str(exc)
            save_firebase_config(base_url, cfg.get("auto_sync", True), last_sync_at=cfg.get("last_sync_at", ""), last_error=err_msg)
            raise
        finally:
            conn.close()


def trigger_background_sync() -> None:
    cfg = load_firebase_config()
    if not cfg.get("database_url") or not cfg.get("auto_sync", True):
        return

    def _run():
        try:
            sync_with_firebase(cfg["database_url"])
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()
