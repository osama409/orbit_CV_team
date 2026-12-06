"""
FastAPI Backend for ORBIT UAV Computer Vision Command Hub.
Serves REST APIs for Auth, Parallel Roadmap Tracking, Dual-Mode Project Stages
(Two Squads & 7 Individual Roles), GitHub Link Submissions, Instructor Reviews,
Contextual Comments, Direct 1-on-1 Messaging, and Announcements, plus the
built React SPA static frontend.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import create_token, get_current_user, sanitize_user
from .db import get_connection, init_and_seed, is_postgres, new_sync_uid, utc_now, verify_password
from .firebase_sync import (
    load_firebase_config,
    save_firebase_config,
    sync_with_firebase,
    test_firebase_connection,
    trigger_background_sync,
)

init_and_seed()

app = FastAPI(title="ORBIT CV Command Hub API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: str
    password: str


class TopicProgressUpdate(BaseModel):
    user_id: int | None = None
    status: Literal["not_started", "in_progress", "completed"] | None = None
    submission_link: str | None = None
    submission_note: str | None = None


class TopicReviewRequest(BaseModel):
    user_id: int
    topic_id: int
    review_status: Literal["none", "pending", "approved", "needs_revision"]
    instructor_feedback: str = ""


class TaskProgressUpdate(BaseModel):
    status: Literal["todo", "in_progress", "in_review", "done"] | None = None
    progress_pct: int | None = Field(default=None, ge=0, le=100)


class TaskAssignUpdate(BaseModel):
    individual_owner_id: int | None = None
    squad_id: str | None = None
    squad_label_ar: str | None = None


class TaskSubmissionCreate(BaseModel):
    link_url: str = Field(min_length=3)
    link_type: Literal["github", "colab", "drive", "video", "docs", "other"] = "github"
    note: str = ""


class SubmissionReviewRequest(BaseModel):
    review_status: Literal["pending", "approved", "needs_revision"]
    instructor_comment: str = ""


class CommentCreate(BaseModel):
    target_type: Literal["task", "topic", "module"]
    target_id: int
    subject_user_id: int | None = None
    body: str = Field(min_length=1)


class DirectMessageCreate(BaseModel):
    body: str = Field(min_length=1)


class AnnouncementCreate(BaseModel):
    title: str = Field(min_length=2)
    body: str = Field(min_length=2)
    priority: Literal["normal", "important"] = "normal"


class OrgModeUpdate(BaseModel):
    mode: Literal["unified", "squad", "individual"]


class FirebaseConfigRequest(BaseModel):
    database_url: str
    auto_sync: bool = True


# ---------------------------------------------------------------------------
# Helper Rollups
# ---------------------------------------------------------------------------

def compute_member_roadmap_stats(conn, user_id: int) -> dict:
    rows = conn.execute(
        """
        SELECT mtp.status, mtp.submission_link, mtp.review_status, rm.track_type
        FROM roadmap_topics rt
        JOIN roadmap_modules rm ON rm.id = rt.module_id
        LEFT JOIN member_topic_progress mtp
          ON mtp.topic_id = rt.id AND mtp.user_id = ?
        """,
        (user_id,),
    ).fetchall()

    total = len(rows)
    completed = sum(1 for r in rows if (r["status"] or "not_started") == "completed")
    in_progress = sum(1 for r in rows if (r["status"] or "not_started") == "in_progress")
    core_rows = [r for r in rows if r["track_type"] == "core_roadmap"]
    core_total = len(core_rows)
    core_completed = sum(1 for r in core_rows if (r["status"] or "not_started") == "completed")
    links_count = sum(1 for r in rows if (r["submission_link"] or "").strip() != "")
    approved_count = sum(1 for r in rows if (r["review_status"] or "none") == "approved")
    pending_count = sum(1 for r in rows if (r["review_status"] or "none") == "pending")

    pct = round((completed / total) * 100) if total else 0
    core_pct = round((core_completed / core_total) * 100) if core_total else 0
    return {
        "total_topics": total,
        "completed_topics": completed,
        "in_progress_topics": in_progress,
        "progress_pct": pct,
        "core_total": core_total,
        "core_completed": core_completed,
        "core_progress_pct": core_pct,
        "links_submitted": links_count,
        "approved_topics": approved_count,
        "pending_reviews": pending_count,
    }


def compute_project_overview(conn) -> dict:
    stages = conn.execute("SELECT * FROM project_stages ORDER BY stage_number").fetchall()
    tasks = conn.execute("SELECT * FROM project_tasks ORDER BY stage_id, step_order").fetchall()

    tasks_by_stage: dict[int, list] = {}
    for t in tasks:
        tasks_by_stage.setdefault(t["stage_id"], []).append(t)

    stage_summaries = []
    overall_weighted = 0.0
    total_stage_weight = sum(s["weight_pct"] for s in stages) or 100

    for s in stages:
        st_tasks = tasks_by_stage.get(s["id"], [])
        t_weight = sum(t["weight_pct"] for t in st_tasks) or 100
        stage_pct = sum(t["progress_pct"] * t["weight_pct"] for t in st_tasks) / t_weight if st_tasks else 0.0
        overall_weighted += stage_pct * (s["weight_pct"] / total_stage_weight)
        done_tasks = sum(1 for t in st_tasks if t["status"] == "done")
        stage_summaries.append(
            {
                "id": s["id"],
                "stage_number": s["stage_number"],
                "title": s["title"],
                "title_ar": s["title_ar"],
                "month_label": s["month_label"],
                "week_range": s["week_range"],
                "weight_pct": s["weight_pct"],
                "progress_pct": round(stage_pct, 1),
                "total_tasks": len(st_tasks),
                "done_tasks": done_tasks,
            }
        )

    # Unified team rollup
    unified_pct = round(sum(t["progress_pct"] for t in tasks) / len(tasks), 1) if tasks else 0.0
    squad_stats = {
        "unified_team": {
            "squad_id": "unified_team",
            "squad_name": "فريق واحد: كلنا الـ 7 معاً",
            "total_tasks": len(tasks),
            "done_tasks": sum(1 for t in tasks if t["status"] == "done"),
            "progress_pct": unified_pct,
        }
    }

    return {
        "overall_progress_pct": round(overall_weighted, 1),
        "total_tasks": len(tasks),
        "done_tasks": sum(1 for t in tasks if t["status"] == "done"),
        "stages": stage_summaries,
        "squads": list(squad_stats.values()),
    }


def get_org_mode(conn) -> str:
    row = conn.execute("SELECT value FROM app_settings WHERE key = 'team_structure_mode'").fetchone()
    return row["value"] if row else "unified"


# ---------------------------------------------------------------------------
# Auth & Account Routes
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "ORBIT CV Command Hub",
        "database": "postgresql" if is_postgres() else "sqlite",
    }


@app.get("/api/demo-accounts")
def list_demo_accounts():
    """Returns non-sensitive account directory so the user can test logging into every account locally."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id, name, arabic_name, email, role, squad_name, individual_role_ar, avatar_color FROM users ORDER BY id"
        ).fetchall()
        return {
            "accounts": [dict(r) for r in rows],
            "default_passwords": {
                "instructor": "Asmaa@2026",
                "team_members": "Orbit@2026",
            },
        }
    finally:
        conn.close()


@app.post("/api/auth/login")
def login(body: LoginRequest):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE lower(email) = lower(?)", (body.email.strip(),)).fetchone()
        if not row or not verify_password(body.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="البريد الإلكتروني أو كلمة المرور غير صحيحة")
        token = create_token(row["id"], row["role"])
        return {"token": token, "user": sanitize_user(row)}
    finally:
        conn.close()


@app.get("/api/auth/me")
def me(current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        unread = conn.execute(
            "SELECT COUNT(*) AS cnt FROM direct_messages WHERE recipient_id = ? AND is_read = 0",
            (current_user["id"],),
        ).fetchone()["cnt"]
        return {"user": current_user, "unread_messages": unread, "team_structure_mode": get_org_mode(conn)}
    finally:
        conn.close()


@app.patch("/api/settings/org-mode")
def update_org_mode(body: OrgModeUpdate, current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES ('team_structure_mode', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (body.mode,),
        )
        conn.commit()
        return {"team_structure_mode": body.mode}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Dashboard & Parallel Timeline Matrix
# ---------------------------------------------------------------------------

@app.get("/api/dashboard")
def get_dashboard(current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        mode = get_org_mode(conn)
        project = compute_project_overview(conn)
        members = conn.execute(
            "SELECT * FROM users WHERE role IN ('lead', 'member') ORDER BY id"
        ).fetchall()
        tasks = conn.execute("SELECT * FROM project_tasks").fetchall()

        member_cards = []
        avg_roadmap = 0.0
        for m in members:
            rm_stats = compute_member_roadmap_stats(conn, m["id"])
            avg_roadmap += rm_stats["progress_pct"]
            owned_tasks = [t for t in tasks if t["individual_owner_id"] == m["id"]]
            owned_pct = (
                round(sum(t["progress_pct"] for t in owned_tasks) / len(owned_tasks), 1)
                if owned_tasks
                else 0.0
            )
            sub_count = conn.execute(
                "SELECT COUNT(*) AS cnt FROM task_submissions WHERE user_id = ?", (m["id"],)
            ).fetchone()["cnt"]
            unread_from_member = conn.execute(
                "SELECT COUNT(*) AS cnt FROM direct_messages WHERE sender_id = ? AND recipient_id = ? AND is_read = 0",
                (m["id"], current_user["id"]),
            ).fetchone()["cnt"]
            member_cards.append(
                {
                    **sanitize_user(m),
                    "roadmap": rm_stats,
                    "owned_tasks_count": len(owned_tasks),
                    "owned_tasks_done": sum(1 for t in owned_tasks if t["status"] == "done"),
                    "owned_tasks_progress_pct": owned_pct,
                    "task_submissions_count": sub_count,
                    "unread_from_member": unread_from_member,
                }
            )

        team_roadmap_avg = round(avg_roadmap / len(members), 1) if members else 0.0

        # Pending review items for Eng. Asmaa (task submissions + topic submissions)
        pending_task_subs = conn.execute(
            """
            SELECT ts.*, pt.code AS task_code, pt.title_ar AS task_title_ar, u.name AS user_name, u.arabic_name AS user_arabic_name
            FROM task_submissions ts
            JOIN project_tasks pt ON pt.id = ts.task_id
            JOIN users u ON u.id = ts.user_id
            WHERE ts.review_status = 'pending'
            ORDER BY ts.created_at DESC
            """
        ).fetchall()

        pending_topic_subs = conn.execute(
            """
            SELECT mtp.*, rt.title AS topic_title, rm.title_ar AS module_title_ar,
                   u.name AS user_name, u.arabic_name AS user_arabic_name
            FROM member_topic_progress mtp
            JOIN roadmap_topics rt ON rt.id = mtp.topic_id
            JOIN roadmap_modules rm ON rm.id = rt.module_id
            JOIN users u ON u.id = mtp.user_id
            WHERE mtp.review_status = 'pending'
            ORDER BY mtp.updated_at DESC
            """
        ).fetchall()

        announcements = conn.execute(
            """
            SELECT a.*, u.name AS author_name, u.arabic_name AS author_arabic_name
            FROM announcements a
            JOIN users u ON u.id = a.author_id
            ORDER BY a.created_at DESC, a.id DESC
            LIMIT 5
            """
        ).fetchall()

        return {
            "team_structure_mode": mode,
            "project": project,
            "team_roadmap_avg_pct": team_roadmap_avg,
            "members": member_cards,
            "pending_task_submissions": [dict(r) for r in pending_task_subs],
            "pending_topic_submissions": [dict(r) for r in pending_topic_subs],
            "announcements": [dict(a) for a in announcements],
        }
    finally:
        conn.close()


@app.get("/api/parallel-matrix")
def get_parallel_matrix(current_user: dict = Depends(get_current_user)):
    """Returns the 3-Month parallel alignment between Roadmap Modules and Project Stages."""
    conn = get_connection()
    try:
        stages = conn.execute("SELECT * FROM project_stages ORDER BY stage_number").fetchall()
        modules = conn.execute("SELECT * FROM roadmap_modules ORDER BY sort_order").fetchall()
        tasks = conn.execute(
            """
            SELECT pt.*, u.name AS owner_name, u.arabic_name AS owner_arabic_name
            FROM project_tasks pt
            LEFT JOIN users u ON u.id = pt.individual_owner_id
            ORDER BY pt.stage_id, pt.step_order
            """
        ).fetchall()

        target_uid = current_user["id"]
        if current_user["role"] == "instructor":
            # Default to Osama if instructor views personal matrix, or aggregate
            first_member = conn.execute("SELECT id FROM users WHERE role = 'lead'").fetchone()
            target_uid = first_member["id"] if first_member else current_user["id"]

        months = []
        for m_num, m_title in [
            (1, "الشهر الأول (الأسابيع 1–4): التأسيس + الداتاسيت + الأساس النظري والـ Baseline"),
            (2, "الشهر الثاني (الأسابيع 5–8): كشف الأجسام الصغيرة + Geo-ref + Edge Pi 5 & MAVLink"),
            (3, "الشهر الثالث (الأسابيع 9–12): الدمج الكامل + محاكاة SITL + التجارب الميدانية"),
        ]:
            m_stages = []
            for s in stages:
                # Map stages 1-2 -> month 1, 3-4 -> month 2, 5-6 -> month 3
                s_month = 1 if s["stage_number"] <= 2 else (2 if s["stage_number"] <= 4 else 3)
                if s_month == m_num:
                    st_tasks = [dict(t) for t in tasks if t["stage_id"] == s["id"]]
                    st_modules = []
                    for mod in modules:
                        if mod["linked_stage_id"] == s["id"]:
                            # Calculate user's completion on this module
                            stats = conn.execute(
                                """
                                SELECT COUNT(*) AS total,
                                       SUM(CASE WHEN mtp.status = 'completed' THEN 1 ELSE 0 END) AS done
                                FROM roadmap_topics rt
                                LEFT JOIN member_topic_progress mtp ON mtp.topic_id = rt.id AND mtp.user_id = ?
                                WHERE rt.module_id = ?
                                """,
                                (target_uid, mod["id"]),
                            ).fetchone()
                            total = stats["total"] or 0
                            done = stats["done"] or 0
                            st_modules.append(
                                {
                                    "id": mod["id"],
                                    "module_code": mod["module_code"],
                                    "title": mod["title"],
                                    "title_ar": mod["title_ar"],
                                    "track_type": mod["track_type"],
                                    "week_range": mod["week_range"],
                                    "parallel_note_ar": mod["parallel_note_ar"],
                                    "resources": json.loads(mod["resources_json"]),
                                    "total_topics": total,
                                    "done_topics": done,
                                    "pct": round((done / total) * 100) if total else 0,
                                }
                            )
                    t_weight = sum(t["weight_pct"] for t in st_tasks) or 100
                    st_pct = round(sum(t["progress_pct"] * t["weight_pct"] for t in st_tasks) / t_weight, 1) if st_tasks else 0.0
                    m_stages.append(
                        {
                            **dict(s),
                            "progress_pct": st_pct,
                            "tasks": st_tasks,
                            "linked_modules": st_modules,
                        }
                    )
            months.append({"month": m_num, "title_ar": m_title, "stages": m_stages})

        return {"months": months}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Roadmap Routes
# ---------------------------------------------------------------------------

@app.get("/api/roadmap")
def get_roadmap(
    member_id: int | None = Query(default=None),
    current_user: dict = Depends(get_current_user),
):
    conn = get_connection()
    try:
        # Determine which member's progress to load
        if member_id is not None:
            target_user_row = conn.execute("SELECT * FROM users WHERE id = ?", (member_id,)).fetchone()
            if not target_user_row:
                raise HTTPException(status_code=404, detail="Member not found")
            target_uid = member_id
        else:
            if current_user["role"] == "instructor":
                first = conn.execute("SELECT * FROM users WHERE role = 'lead'").fetchone()
                target_user_row = first
                target_uid = first["id"]
            else:
                target_user_row = conn.execute("SELECT * FROM users WHERE id = ?", (current_user["id"],)).fetchone()
                target_uid = current_user["id"]

        modules = conn.execute(
            """
            SELECT rm.*, ps.stage_number, ps.title_ar AS linked_stage_title_ar
            FROM roadmap_modules rm
            LEFT JOIN project_stages ps ON ps.id = rm.linked_stage_id
            ORDER BY rm.sort_order
            """
        ).fetchall()

        topics = conn.execute(
            """
            SELECT rt.*, mtp.status, mtp.submission_link, mtp.submission_note,
                   mtp.review_status, mtp.instructor_feedback, mtp.updated_at
            FROM roadmap_topics rt
            LEFT JOIN member_topic_progress mtp
              ON mtp.topic_id = rt.id AND mtp.user_id = ?
            ORDER BY rt.module_id, rt.sort_order
            """,
            (target_uid,),
        ).fetchall()

        # Fetch topic comments scoped to this member
        topic_comments = conn.execute(
            """
            SELECT c.*, u.name AS author_name, u.arabic_name AS author_arabic_name, u.role AS author_role
            FROM comments c
            JOIN users u ON u.id = c.author_id
            WHERE c.target_type = 'topic' AND c.subject_user_id = ?
            ORDER BY c.created_at ASC, c.id ASC
            """,
            (target_uid,),
        ).fetchall()

        comments_by_topic: dict[int, list] = {}
        for c in topic_comments:
            comments_by_topic.setdefault(c["target_id"], []).append(dict(c))

        topics_by_module: dict[int, list] = {}
        for t in topics:
            t_dict = dict(t)
            t_dict["status"] = t_dict["status"] or "not_started"
            t_dict["submission_link"] = t_dict["submission_link"] or ""
            t_dict["submission_note"] = t_dict["submission_note"] or ""
            t_dict["review_status"] = t_dict["review_status"] or "none"
            t_dict["instructor_feedback"] = t_dict["instructor_feedback"] or ""
            t_dict["comments"] = comments_by_topic.get(t["id"], [])
            topics_by_module.setdefault(t["module_id"], []).append(t_dict)

        result_modules = []
        for m in modules:
            mod_topics = topics_by_module.get(m["id"], [])
            total = len(mod_topics)
            done = sum(1 for t in mod_topics if t["status"] == "completed")
            result_modules.append(
                {
                    "id": m["id"],
                    "module_code": m["module_code"],
                    "title": m["title"],
                    "title_ar": m["title_ar"],
                    "track_type": m["track_type"],
                    "month_num": m["month_num"],
                    "week_range": m["week_range"],
                    "linked_stage_id": m["linked_stage_id"],
                    "stage_number": m["stage_number"],
                    "linked_stage_title_ar": m["linked_stage_title_ar"],
                    "parallel_note_ar": m["parallel_note_ar"],
                    "resources": json.loads(m["resources_json"]),
                    "topics": mod_topics,
                    "total_topics": total,
                    "completed_topics": done,
                    "progress_pct": round((done / total) * 100) if total else 0,
                }
            )

        members_list = conn.execute(
            "SELECT id, name, arabic_name, role, squad_name, individual_role_ar, avatar_color FROM users WHERE role IN ('lead', 'member') ORDER BY id"
        ).fetchall()

        return {
            "viewing_member": sanitize_user(target_user_row),
            "summary": compute_member_roadmap_stats(conn, target_uid),
            "modules": result_modules,
            "members": [dict(m) for m in members_list],
        }
    finally:
        conn.close()


@app.patch("/api/roadmap/topic/{topic_id}")
def update_topic_progress(
    topic_id: int,
    body: TopicProgressUpdate,
    current_user: dict = Depends(get_current_user),
):
    conn = get_connection()
    try:
        topic = conn.execute("SELECT id FROM roadmap_topics WHERE id = ?", (topic_id,)).fetchone()
        if not topic:
            raise HTTPException(status_code=404, detail="Topic not found")

        target_uid = current_user["id"]
        if body.user_id is not None and body.user_id != current_user["id"]:
            if current_user["role"] not in ("instructor", "lead"):
                raise HTTPException(status_code=403, detail="Only Instructor or Team Lead can edit another member's progress")
            target_uid = body.user_id

        existing = conn.execute(
            "SELECT * FROM member_topic_progress WHERE user_id = ? AND topic_id = ?",
            (target_uid, topic_id),
        ).fetchone()

        now = utc_now()
        new_status = body.status if body.status is not None else (existing["status"] if existing else "not_started")
        new_link = body.submission_link.strip() if body.submission_link is not None else (existing["submission_link"] if existing else "")
        new_note = body.submission_note.strip() if body.submission_note is not None else (existing["submission_note"] if existing else "")

        old_review = existing["review_status"] if existing else "none"
        old_reviewed_at = existing["reviewed_at"] if existing else ""
        new_review = old_review
        new_reviewed_at = old_reviewed_at
        # If member submits/changes a link, mark as pending review and bump reviewed_at
        if body.submission_link is not None:
            if new_link:
                new_review = "pending"
                new_reviewed_at = now
            else:
                new_review = "none"
                new_reviewed_at = now

        if existing:
            conn.execute(
                """
                UPDATE member_topic_progress
                SET status = ?, submission_link = ?, submission_note = ?, review_status = ?, updated_at = ?, reviewed_at = ?
                WHERE user_id = ? AND topic_id = ?
                """,
                (new_status, new_link, new_note, new_review, now, new_reviewed_at, target_uid, topic_id),
            )
        else:
            conn.execute(
                """
                INSERT INTO member_topic_progress (
                    user_id, topic_id, status, submission_link, submission_note,
                    review_status, instructor_feedback, updated_at, reviewed_at
                ) VALUES (?, ?, ?, ?, ?, ?, '', ?, ?)
                """,
                (target_uid, topic_id, new_status, new_link, new_note, new_review, now, new_reviewed_at),
            )

        conn.commit()
        trigger_background_sync()
        return {"ok": True, "summary": compute_member_roadmap_stats(conn, target_uid)}
    finally:
        conn.close()


@app.post("/api/roadmap/review")
def review_topic(body: TopicReviewRequest, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "instructor":
        raise HTTPException(status_code=403, detail="Only Eng. Asmaa (Instructor) can review roadmap topics")
    conn = get_connection()
    try:
        now = utc_now()
        existing = conn.execute(
            "SELECT id FROM member_topic_progress WHERE user_id = ? AND topic_id = ?",
            (body.user_id, body.topic_id),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE member_topic_progress
                SET review_status = ?, instructor_feedback = ?, updated_at = ?, reviewed_at = ?
                WHERE user_id = ? AND topic_id = ?
                """,
                (body.review_status, body.instructor_feedback.strip(), now, now, body.user_id, body.topic_id),
            )
        else:
            conn.execute(
                """
                INSERT INTO member_topic_progress (
                    user_id, topic_id, status, submission_link, submission_note,
                    review_status, instructor_feedback, updated_at, reviewed_at
                ) VALUES (?, ?, 'not_started', '', '', ?, ?, ?, ?)
                """,
                (body.user_id, body.topic_id, body.review_status, body.instructor_feedback.strip(), now, now),
            )
        conn.commit()
        trigger_background_sync()
        return {"ok": True}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Project Stages, Tasks & Dual-Mode View
# ---------------------------------------------------------------------------

@app.get("/api/project")
def get_project(
    mode: str | None = Query(default=None),
    current_user: dict = Depends(get_current_user),
):
    conn = get_connection()
    try:
        active_mode = mode if mode in ("squad", "individual") else get_org_mode(conn)
        stages = conn.execute("SELECT * FROM project_stages ORDER BY stage_number").fetchall()
        tasks = conn.execute(
            """
            SELECT pt.*,
                   u.name AS owner_name, u.arabic_name AS owner_arabic_name,
                   u.individual_role_ar AS owner_role_ar, u.avatar_color AS owner_color,
                   rm.module_code AS parallel_module_code, rm.title_ar AS parallel_module_title_ar
            FROM project_tasks pt
            LEFT JOIN users u ON u.id = pt.individual_owner_id
            LEFT JOIN roadmap_modules rm ON rm.id = pt.parallel_module_id
            ORDER BY pt.stage_id, pt.step_order
            """
        ).fetchall()

        submissions = conn.execute(
            """
            SELECT ts.*, u.name AS user_name, u.arabic_name AS user_arabic_name, u.avatar_color AS user_color
            FROM task_submissions ts
            JOIN users u ON u.id = ts.user_id
            ORDER BY ts.created_at DESC, ts.id DESC
            """
        ).fetchall()

        task_comments = conn.execute(
            """
            SELECT c.*, u.name AS author_name, u.arabic_name AS author_arabic_name, u.role AS author_role
            FROM comments c
            JOIN users u ON u.id = c.author_id
            WHERE c.target_type = 'task'
            ORDER BY c.created_at ASC, c.id ASC
            """
        ).fetchall()

        subs_by_task: dict[int, list] = {}
        for s in submissions:
            subs_by_task.setdefault(s["task_id"], []).append(dict(s))

        comments_by_task: dict[int, list] = {}
        for c in task_comments:
            comments_by_task.setdefault(c["target_id"], []).append(dict(c))

        tasks_by_stage: dict[int, list] = {}
        for t in tasks:
            td = dict(t)
            td["submissions"] = subs_by_task.get(t["id"], [])
            td["comments"] = comments_by_task.get(t["id"], [])
            tasks_by_stage.setdefault(t["stage_id"], []).append(td)

        stage_list = []
        for s in stages:
            st_tasks = tasks_by_stage.get(s["id"], [])
            t_weight = sum(t["weight_pct"] for t in st_tasks) or 100
            st_pct = round(sum(t["progress_pct"] * t["weight_pct"] for t in st_tasks) / t_weight, 1) if st_tasks else 0.0
            stage_list.append(
                {
                    **dict(s),
                    "progress_pct": st_pct,
                    "done_tasks": sum(1 for t in st_tasks if t["status"] == "done"),
                    "total_tasks": len(st_tasks),
                    "tasks": st_tasks,
                }
            )

        members = conn.execute(
            "SELECT id, name, arabic_name, role, squad_id, squad_name, individual_role_title, individual_role_ar, avatar_color FROM users WHERE role IN ('lead', 'member') ORDER BY id"
        ).fetchall()

        overview = compute_project_overview(conn)
        return {
            "team_structure_mode": active_mode,
            "overview": overview,
            "stages": stage_list,
            "members": [dict(m) for m in members],
        }
    finally:
        conn.close()


@app.patch("/api/project/tasks/{task_id}/progress")
def update_task_progress(
    task_id: int,
    body: TaskProgressUpdate,
    current_user: dict = Depends(get_current_user),
):
    conn = get_connection()
    try:
        task = conn.execute("SELECT * FROM project_tasks WHERE id = ?", (task_id,)).fetchone()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        new_status = body.status if body.status is not None else task["status"]
        new_pct = body.progress_pct if body.progress_pct is not None else task["progress_pct"]

        # Keep status & progress consistent when only one is provided
        if body.status == "done" and body.progress_pct is None:
            new_pct = 100
        elif body.status == "todo" and body.progress_pct is None:
            new_pct = 0
        elif body.status == "in_progress" and body.progress_pct is None and new_pct == 0:
            new_pct = 40
        elif body.status == "in_review" and body.progress_pct is None and new_pct < 85:
            new_pct = 85

        if body.progress_pct is not None and body.status is None:
            if new_pct == 100:
                new_status = "done"
            elif new_pct == 0:
                new_status = "todo"
            elif new_pct >= 85:
                new_status = "in_review"
            else:
                new_status = "in_progress"

        conn.execute(
            "UPDATE project_tasks SET status = ?, progress_pct = ?, updated_at = ? WHERE id = ?",
            (new_status, new_pct, utc_now(), task_id),
        )
        conn.commit()
        trigger_background_sync()
        return {"ok": True, "overview": compute_project_overview(conn)}
    finally:
        conn.close()


@app.patch("/api/project/tasks/{task_id}/assign")
def reassign_task(
    task_id: int,
    body: TaskAssignUpdate,
    current_user: dict = Depends(get_current_user),
):
    if current_user["role"] not in ("instructor", "lead"):
        raise HTTPException(status_code=403, detail="Only Instructor or Team Lead can reassign tasks")
    conn = get_connection()
    try:
        task = conn.execute("SELECT * FROM project_tasks WHERE id = ?", (task_id,)).fetchone()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        owner_id = body.individual_owner_id if body.individual_owner_id is not None else task["individual_owner_id"]
        sq_id = body.squad_id if body.squad_id is not None else task["squad_id"]
        sq_label = body.squad_label_ar if body.squad_label_ar is not None else task["squad_label_ar"]

        conn.execute(
            "UPDATE project_tasks SET individual_owner_id = ?, squad_id = ?, squad_label_ar = ?, updated_at = ? WHERE id = ?",
            (owner_id, sq_id, sq_label, utc_now(), task_id),
        )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


@app.post("/api/project/tasks/{task_id}/submit-link")
def submit_task_link(
    task_id: int,
    body: TaskSubmissionCreate,
    current_user: dict = Depends(get_current_user),
):
    conn = get_connection()
    try:
        task = conn.execute("SELECT * FROM project_tasks WHERE id = ?", (task_id,)).fetchone()
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        now = utc_now()
        conn.execute(
            """
            INSERT INTO task_submissions (
                sync_uid, task_id, user_id, link_url, link_type, note, review_status, instructor_comment, created_at, reviewed_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'pending', '', ?, '')
            """,
            (new_sync_uid(), task_id, current_user["id"], body.link_url.strip(), body.link_type, body.note.strip(), now),
        )
        if task["status"] == "todo":
            new_pct = max(int(task["progress_pct"]), 80)
            conn.execute(
                "UPDATE project_tasks SET status = 'in_review', progress_pct = ?, updated_at = ? WHERE id = ?",
                (new_pct, now, task_id),
            )
        conn.commit()
        trigger_background_sync()
        return {"ok": True}
    finally:
        conn.close()


@app.post("/api/project/submissions/{submission_id}/review")
def review_task_submission(
    submission_id: int,
    body: SubmissionReviewRequest,
    current_user: dict = Depends(get_current_user),
):
    if current_user["role"] != "instructor":
        raise HTTPException(status_code=403, detail="Only Eng. Asmaa (Instructor) can review task submissions")
    conn = get_connection()
    try:
        sub = conn.execute("SELECT * FROM task_submissions WHERE id = ?", (submission_id,)).fetchone()
        if not sub:
            raise HTTPException(status_code=404, detail="Submission not found")

        now = utc_now()
        conn.execute(
            """
            UPDATE task_submissions
            SET review_status = ?, instructor_comment = ?, reviewed_at = ?
            WHERE id = ?
            """,
            (body.review_status, body.instructor_comment.strip(), now, submission_id),
        )
        if body.review_status == "approved":
            conn.execute(
                "UPDATE project_tasks SET status = 'done', progress_pct = 100, updated_at = ? WHERE id = ?",
                (now, sub["task_id"]),
            )
        elif body.review_status == "needs_revision":
            task_row = conn.execute(
                "SELECT progress_pct FROM project_tasks WHERE id = ?", (sub["task_id"],)
            ).fetchone()
            capped_pct = min(int(task_row["progress_pct"]), 70) if task_row else 70
            conn.execute(
                "UPDATE project_tasks SET status = 'in_progress', progress_pct = ?, updated_at = ? WHERE id = ?",
                (capped_pct, now, sub["task_id"]),
            )
        conn.commit()
        trigger_background_sync()
        return {"ok": True}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Member Deep-Dive Inspector (For Eng. Asmaa & Team)
# ---------------------------------------------------------------------------

@app.get("/api/team/members/{member_id}")
def get_member_detail(member_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (member_id,)).fetchone()
        if not user_row:
            raise HTTPException(status_code=404, detail="Member not found")

        rm_stats = compute_member_roadmap_stats(conn, member_id)
        mod_breakdown = conn.execute(
            """
            SELECT rm.id, rm.module_code, rm.title, rm.title_ar, rm.track_type, rm.week_range,
                   COUNT(rt.id) AS total_topics,
                   SUM(CASE WHEN mtp.status = 'completed' THEN 1 ELSE 0 END) AS completed_topics,
                   SUM(CASE WHEN TRIM(COALESCE(mtp.submission_link, '')) != '' THEN 1 ELSE 0 END) AS links_count
            FROM roadmap_modules rm
            JOIN roadmap_topics rt ON rt.module_id = rm.id
            LEFT JOIN member_topic_progress mtp ON mtp.topic_id = rt.id AND mtp.user_id = ?
            GROUP BY rm.id, rm.module_code, rm.title, rm.title_ar, rm.track_type, rm.week_range, rm.sort_order
            ORDER BY rm.sort_order
            """,
            (member_id,),
        ).fetchall()

        topic_links = conn.execute(
            """
            SELECT mtp.*, rt.title AS topic_title, rm.module_code, rm.title_ar AS module_title_ar
            FROM member_topic_progress mtp
            JOIN roadmap_topics rt ON rt.id = mtp.topic_id
            JOIN roadmap_modules rm ON rm.id = rt.module_id
            WHERE mtp.user_id = ? AND TRIM(mtp.submission_link) != ''
            ORDER BY mtp.updated_at DESC
            """,
            (member_id,),
        ).fetchall()

        assigned_tasks = conn.execute(
            """
            SELECT pt.*, ps.stage_number, ps.title_ar AS stage_title_ar
            FROM project_tasks pt
            JOIN project_stages ps ON ps.id = pt.stage_id
            WHERE pt.individual_owner_id = ?
            ORDER BY ps.stage_number, pt.step_order
            """,
            (member_id,),
        ).fetchall()

        task_subs = conn.execute(
            """
            SELECT ts.*, pt.code AS task_code, pt.title_ar AS task_title_ar
            FROM task_submissions ts
            JOIN project_tasks pt ON pt.id = ts.task_id
            WHERE ts.user_id = ?
            ORDER BY ts.created_at DESC
            """,
            (member_id,),
        ).fetchall()

        return {
            "member": sanitize_user(user_row),
            "roadmap_summary": rm_stats,
            "module_breakdown": [
                {
                    **dict(m),
                    "progress_pct": round((m["completed_topics"] / m["total_topics"]) * 100) if m["total_topics"] else 0,
                }
                for m in mod_breakdown
            ],
            "topic_submissions": [dict(t) for t in topic_links],
            "assigned_tasks": [dict(t) for t in assigned_tasks],
            "task_submissions": [dict(s) for s in task_subs],
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Comments, Direct Messages & Announcements
# ---------------------------------------------------------------------------

@app.post("/api/comments")
def create_comment(body: CommentCreate, current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        now = utc_now()
        row = conn.execute(
            """
            INSERT INTO comments (sync_uid, target_type, target_id, subject_user_id, author_id, body, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            (new_sync_uid(), body.target_type, body.target_id, body.subject_user_id, current_user["id"], body.body.strip(), now),
        ).fetchone()
        conn.commit()
        trigger_background_sync()
        return {
            "id": row["id"],
            "target_type": body.target_type,
            "target_id": body.target_id,
            "subject_user_id": body.subject_user_id,
            "author_id": current_user["id"],
            "author_name": current_user["name"],
            "author_arabic_name": current_user["arabic_name"],
            "author_role": current_user["role"],
            "body": body.body.strip(),
            "created_at": now,
        }
    finally:
        conn.close()


@app.get("/api/messages/threads")
def list_message_threads(current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        peers = conn.execute(
            "SELECT * FROM users WHERE id != ? ORDER BY CASE WHEN role='instructor' THEN 0 WHEN role='lead' THEN 1 ELSE 2 END, id",
            (current_user["id"],),
        ).fetchall()

        threads = []
        for p in peers:
            last_msg = conn.execute(
                """
                SELECT * FROM direct_messages
                WHERE (sender_id = ? AND recipient_id = ?) OR (sender_id = ? AND recipient_id = ?)
                ORDER BY id DESC LIMIT 1
                """,
                (current_user["id"], p["id"], p["id"], current_user["id"]),
            ).fetchone()
            unread = conn.execute(
                "SELECT COUNT(*) AS cnt FROM direct_messages WHERE sender_id = ? AND recipient_id = ? AND is_read = 0",
                (p["id"], current_user["id"]),
            ).fetchone()["cnt"]
            threads.append(
                {
                    "peer": sanitize_user(p),
                    "unread_count": unread,
                    "last_message": dict(last_msg) if last_msg else None,
                }
            )
        return {"threads": threads}
    finally:
        conn.close()


@app.get("/api/messages/{peer_id}")
def get_conversation(peer_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        peer = conn.execute("SELECT * FROM users WHERE id = ?", (peer_id,)).fetchone()
        if not peer:
            raise HTTPException(status_code=404, detail="Peer user not found")

        # Mark incoming messages as read
        conn.execute(
            "UPDATE direct_messages SET is_read = 1 WHERE sender_id = ? AND recipient_id = ? AND is_read = 0",
            (peer_id, current_user["id"]),
        )
        conn.commit()

        msgs = conn.execute(
            """
            SELECT dm.*, su.name AS sender_name, su.arabic_name AS sender_arabic_name
            FROM direct_messages dm
            JOIN users su ON su.id = dm.sender_id
            WHERE (dm.sender_id = ? AND dm.recipient_id = ?)
               OR (dm.sender_id = ? AND dm.recipient_id = ?)
            ORDER BY dm.id ASC
            """,
            (current_user["id"], peer_id, peer_id, current_user["id"]),
        ).fetchall()

        return {"peer": sanitize_user(peer), "messages": [dict(m) for m in msgs]}
    finally:
        conn.close()


@app.post("/api/messages/{peer_id}")
def send_message(peer_id: int, body: DirectMessageCreate, current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        peer = conn.execute("SELECT id FROM users WHERE id = ?", (peer_id,)).fetchone()
        if not peer:
            raise HTTPException(status_code=404, detail="Recipient not found")
        now = utc_now()
        row = conn.execute(
            "INSERT INTO direct_messages (sync_uid, sender_id, recipient_id, body, is_read, created_at) VALUES (?, ?, ?, ?, 0, ?) RETURNING id",
            (new_sync_uid(), current_user["id"], peer_id, body.body.strip(), now),
        ).fetchone()
        conn.commit()
        trigger_background_sync()
        return {
            "id": row["id"],
            "sender_id": current_user["id"],
            "recipient_id": peer_id,
            "body": body.body.strip(),
            "is_read": 0,
            "created_at": now,
        }
    finally:
        conn.close()


@app.get("/api/announcements")
def list_announcements(current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT a.*, u.name AS author_name, u.arabic_name AS author_arabic_name, u.role AS author_role
            FROM announcements a
            JOIN users u ON u.id = a.author_id
            ORDER BY a.id DESC
            """
        ).fetchall()
        return {"announcements": [dict(r) for r in rows]}
    finally:
        conn.close()


@app.post("/api/announcements")
def create_announcement(body: AnnouncementCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ("instructor", "lead"):
        raise HTTPException(status_code=403, detail="Only Instructor or Team Lead can post announcements")
    conn = get_connection()
    try:
        now = utc_now()
        row = conn.execute(
            "INSERT INTO announcements (sync_uid, author_id, title, body, priority, created_at) VALUES (?, ?, ?, ?, ?, ?) RETURNING id",
            (new_sync_uid(), current_user["id"], body.title.strip(), body.body.strip(), body.priority, now),
        ).fetchone()
        conn.commit()
        trigger_background_sync()
        return {"id": row["id"], "ok": True}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Firebase Realtime Database Cloud Sync Routes
# ---------------------------------------------------------------------------

@app.get("/api/firebase/status")
def firebase_status(current_user: dict = Depends(get_current_user)):
    cfg = load_firebase_config()
    return {
        "configured": bool(cfg.get("database_url")),
        "database_url": cfg.get("database_url", ""),
        "auto_sync": cfg.get("auto_sync", True),
        "last_sync_at": cfg.get("last_sync_at", ""),
        "last_error": cfg.get("last_error", ""),
    }


@app.post("/api/firebase/config")
def firebase_save_config(body: FirebaseConfigRequest, current_user: dict = Depends(get_current_user)):
    url = body.database_url.strip()
    if not url:
        cfg = save_firebase_config("", auto_sync=False)
        return {"configured": False, "database_url": "", "auto_sync": False, "message": "تم فصل المزامنة السحابية."}
    try:
        clean_url = test_firebase_connection(url)
        save_firebase_config(clean_url, auto_sync=body.auto_sync)
        result = sync_with_firebase(clean_url)
        return result
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/firebase/sync")
def firebase_sync_now(current_user: dict = Depends(get_current_user)):
    cfg = load_firebase_config()
    if not cfg.get("database_url"):
        raise HTTPException(status_code=400, detail="لم يتم ضبط رابط Firebase Realtime Database بعد.")
    try:
        return sync_with_firebase(cfg["database_url"])
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Serve Built Frontend (Vite dist)
# ---------------------------------------------------------------------------

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            if candidate.suffix == ".webmanifest":
                return FileResponse(str(candidate), media_type="application/manifest+json")
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
