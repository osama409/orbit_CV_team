"""
Database initialization, schema, migrations, and seed data for ORBIT CV Command Hub.
Supports local SQLite (with optional Firebase Realtime DB cloud sync) and PostgreSQL.
Uses Unified One-Team Collaborative Stages (Step 1.1 -> Step 6.3) where all 7 CV
engineers work together on every stage and task.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = Path(os.environ.get("ORBIT_HUB_DB_PATH", str(DB_DIR / "orbit_hub.db")))


def get_database_url() -> str:
    raw = os.environ.get("DATABASE_URL", "").strip()
    if raw.lower().startswith("psql "):
        raw = raw[5:].strip()
    if (raw.startswith("'") and raw.endswith("'")) or (raw.startswith('"') and raw.endswith('"')):
        raw = raw[1:-1].strip()
    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://") :]
    return raw


def is_postgres() -> bool:
    return bool(get_database_url())


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def new_sync_uid() -> str:
    return uuid.uuid4().hex


def hash_password(password: str, salt: str | None = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return secrets.compare_digest(dk.hex(), expected_hex)


def _convert_qmarks_to_percent_s(sql: str) -> str:
    out: list[str] = []
    in_quote = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_quote and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_quote = not in_quote
        elif ch == "?" and not in_quote:
            out.append("%s")
        elif ch == "%" and not in_quote:
            out.append("%%")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class CompatPostgresCursor:
    def __init__(self, pg_cursor):
        self._cur = pg_cursor

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    @property
    def rowcount(self):
        return self._cur.rowcount


class CompatPostgresConnection:
    def __init__(self, pg_conn):
        self._conn = pg_conn

    def execute(self, sql: str, params: tuple | list = ()):
        converted = _convert_qmarks_to_percent_s(sql)
        cur = self._conn.cursor()
        if params:
            cur.execute(converted, params)
        else:
            cur.execute(converted)
        return CompatPostgresCursor(cur)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def get_connection():
    db_url = get_database_url()
    if db_url:
        import psycopg
        from psycopg.rows import dict_row

        pg_conn = psycopg.connect(db_url, row_factory=dict_row)
        return CompatPostgresConnection(pg_conn)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS app_settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id {PK_AUTO},
        name TEXT NOT NULL,
        arabic_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('instructor', 'lead', 'member')),
        squad_id TEXT NOT NULL,
        squad_name TEXT NOT NULL,
        individual_role_title TEXT NOT NULL,
        individual_role_ar TEXT NOT NULL,
        avatar_color TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS project_stages (
        id {PK_AUTO},
        stage_number INTEGER NOT NULL UNIQUE,
        title TEXT NOT NULL,
        title_ar TEXT NOT NULL,
        month_label TEXT NOT NULL,
        week_range TEXT NOT NULL,
        weight_pct INTEGER NOT NULL,
        objective_ar TEXT NOT NULL,
        acceptance_kpi TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS roadmap_modules (
        id {PK_AUTO},
        module_code TEXT NOT NULL,
        title TEXT NOT NULL,
        title_ar TEXT NOT NULL,
        track_type TEXT NOT NULL CHECK(track_type IN ('core_roadmap', 'systems_bridge')),
        month_num INTEGER NOT NULL,
        week_range TEXT NOT NULL,
        linked_stage_id INTEGER REFERENCES project_stages(id),
        parallel_note_ar TEXT NOT NULL,
        resources_json TEXT NOT NULL DEFAULT '[]',
        sort_order INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS roadmap_topics (
        id {PK_AUTO},
        module_id INTEGER NOT NULL REFERENCES roadmap_modules(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        sort_order INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS member_topic_progress (
        id {PK_AUTO},
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        topic_id INTEGER NOT NULL REFERENCES roadmap_topics(id) ON DELETE CASCADE,
        status TEXT NOT NULL DEFAULT 'not_started' CHECK(status IN ('not_started', 'in_progress', 'completed')),
        submission_link TEXT NOT NULL DEFAULT '',
        submission_note TEXT NOT NULL DEFAULT '',
        review_status TEXT NOT NULL DEFAULT 'none' CHECK(review_status IN ('none', 'pending', 'approved', 'needs_revision')),
        instructor_feedback TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL,
        reviewed_at TEXT NOT NULL DEFAULT '',
        UNIQUE(user_id, topic_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS project_tasks (
        id {PK_AUTO},
        stage_id INTEGER NOT NULL REFERENCES project_stages(id) ON DELETE CASCADE,
        step_order INTEGER NOT NULL,
        code TEXT NOT NULL,
        title TEXT NOT NULL,
        title_ar TEXT NOT NULL,
        description_ar TEXT NOT NULL,
        weight_pct INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'todo' CHECK(status IN ('todo', 'in_progress', 'in_review', 'done')),
        progress_pct INTEGER NOT NULL DEFAULT 0 CHECK(progress_pct >= 0 AND progress_pct <= 100),
        squad_id TEXT NOT NULL,
        squad_label_ar TEXT NOT NULL,
        individual_owner_id INTEGER REFERENCES users(id),
        parallel_module_id INTEGER REFERENCES roadmap_modules(id),
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS task_submissions (
        id {PK_AUTO},
        sync_uid TEXT NOT NULL DEFAULT '',
        task_id INTEGER NOT NULL REFERENCES project_tasks(id) ON DELETE CASCADE,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        link_url TEXT NOT NULL,
        link_type TEXT NOT NULL DEFAULT 'github',
        note TEXT NOT NULL DEFAULT '',
        review_status TEXT NOT NULL DEFAULT 'pending' CHECK(review_status IN ('pending', 'approved', 'needs_revision')),
        instructor_comment TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        reviewed_at TEXT NOT NULL DEFAULT ''
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS comments (
        id {PK_AUTO},
        sync_uid TEXT NOT NULL DEFAULT '',
        target_type TEXT NOT NULL CHECK(target_type IN ('task', 'topic', 'module')),
        target_id INTEGER NOT NULL,
        subject_user_id INTEGER REFERENCES users(id),
        author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        body TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS direct_messages (
        id {PK_AUTO},
        sync_uid TEXT NOT NULL DEFAULT '',
        sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        recipient_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        body TEXT NOT NULL,
        is_read INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS announcements (
        id {PK_AUTO},
        sync_uid TEXT NOT NULL DEFAULT '',
        author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        priority TEXT NOT NULL DEFAULT 'normal' CHECK(priority IN ('normal', 'important')),
        created_at TEXT NOT NULL
    )
    """,
]


UNIFIED_STAGES = [
    (
        1,
        "Setup, GitHub Workflow & Dataset Strategy Selection",
        "المرحلة 1: التأسيس وتنظيم GitHub واختيار استراتيجية الداتاسيت",
        "الشهر 1 (Month 1)",
        "الأسبوع 1 – 2",
        15,
        "تجهيز بيئة عمل برمجية موحدة على أجهزة الـ 7 مهندسين، فهم الأبعاد الهندسية للعلم في كاميرا Siyi A8 Mini من ارتفاع 50–100م، والاتفاق الجماعي على مصادر الداتاسيت قبل جمع أي صور.",
        "مستودع GitHub شغال عند الـ 7 مهندسين + جدول حسابات الـ GSD + وثيقة اختيار الداتاسيت المعتمدة من م. أسماء إبراهيم",
    ),
    (
        2,
        "Dataset Collection, Annotation, Augmentation & Baseline YOLO",
        "المرحلة 2: تجميع الداتاسيت، الـ Annotation، وتدريب أول موديل YOLO",
        "الشهر 1 (Month 1)",
        "الأسبوع 3 – 4",
        20,
        "بناء أول نسخة داتاسيت قوية Dataset v1.0 بمجهود التيم كله، وتطبيق المعالجة والـ Augmentation عليها، ثم تدريب أول موديل YOLO مشترك نختبر به دقة الكشف ونحلل أخطاءه سوا.",
        "اعتماد Dataset v1.0 نظيفة + موديل Baseline مشترك يحقق دقة mAP@0.5 بنسبة 80% فأكثر مع تحليل جماعي للأخطاء",
    ),
    (
        3,
        "Small Object Tuning, Camera Calibration & Geo-referencing",
        "المرحلة 3: تحسين الأجسام الصغيرة + معايرة الكاميرا وحساب الـ GPS",
        "الشهر 2 (Month 2)",
        "الأسبوع 5 – 7",
        20,
        "نصل معاً لأعلى دقة كشف للأعلام الصغيرة والمطوية من ارتفاع 100م، وفي نفس الوقت ننفذ سوا المعايرة العملية للكاميرا ومعادلات تحويل البيكسل لإحداثيات GPS دقيقة.",
        "دقة كشف 90% فأكثر + معايرة حقيقية للكاميرا (خطأ إسقاط أقل من 0.5 px) + نجاح اختبارات الـ Geo-referencing بخطأ أقل من 5 أمتار",
    ),
    (
        4,
        "Edge Optimization (Pi 5), RTSP Stream & MAVLink Bridge",
        "المرحلة 4: تسريع الموديل على Pi 5 وسحب البث وربط الـ MAVLink",
        "الشهر 2 (Month 2)",
        "الأسبوع 7 – 9",
        15,
        "نختبر العتاد الفعلي سوا في المعمل: نشغّل الموديل على كمبيوتر الطائرة (Raspberry Pi 5) بأعلى سرعة، نسحب بث كاميرا السiyi بدون تأخير، ونربط مع الفلايت كنترول (Pixhawk).",
        "زمن معالجة على Pi 5 يحقق 40ms فأقل لكل فريم + بث RTSP بدون تأخير متراكم + استقبال Telemetry وإرسال أوامر MAVLink بنجاح",
    ),
    (
        5,
        "Full Pipeline, Mission State Machine & SITL/HIL Simulation",
        "المرحلة 5: دمج المنظومة بالكامل واختبارات المحاكاة والـ HIL",
        "الشهر 3 (Month 3)",
        "الأسبوع 9 – 10",
        15,
        "تجميع كل أجزاء المشروع في كود واحد متكامل لـ Mission 2، وإجراء كل التستات والاختبارات في المحاكاة ثم على الطاولة بالعتاد الكامل لمدة 20 دقيقة معاً قبل أول طلعة طيران.",
        "نجاح دورة Mission 2 كاملة في SITL بخطأ أقل من 5 أمتار + نجاح اختبار HIL أرضي لمدة 20 دقيقة متواصلة فأكثر",
    ),
    (
        6,
        "Field Flight Trials, Precision Airdrop & Official Deliverables",
        "المرحلة 6: التجارب الميدانية ومعايرة الإسقاط والتسليم النهائي",
        "الشهر 3 (Month 3)",
        "الأسبوع 11 – 12",
        15,
        "نزول الفريق كله لتجارب الطيران الواقعية في الصحراء/المطار، قياس الأخطاء الفعلية وضبطها حتى نضمن الدرجات الكاملة، وتجهيز ملفات المسابقة الرسمية وفيديو الـ FRR معاً.",
        "خطأ GPS ميداني أقل من 15 متراً + دقة إسقاط أقل من 5 أمتار من ارتفاع 50 متراً فأكثر + تسليم فيديو FRR وإصدار v1.0",
    ),
]


# Unified One-Team Tasks (Step 1.1 -> Step 6.3): NO squad splits, NO individual task silos
UNIFIED_TASKS = [
    # Stage 1
    (
        1, 1, "Step 1.1",
        "Shared GitHub Repo & Environment Setup (All 7 Together)",
        "تجهيز بيئة العمل وـ GitHub Repo المشترك للـ 7 مهندسين",
        "كلنا بنعمل Clone لنفس المستودع ونسطب نفس مكتبات requirements.txt، ونرتب مجلدات src/ وconfigs/ وdocs/ وtests/ ونكتب الهيكل العام لكلاسات المشروع بالـ OOP سوا على GitHub.",
        30, "1-3",
    ),
    (
        1, 2, "Step 1.2",
        "Camera & GSD Calculations for 50-100m (Group Session)",
        "حسابات الكاميرا والـ GSD لارتفاع 50–100 متر (جلسة حسابية جماعية)",
        "في ميتنج جماعي نحسب سوا قيمة الـ GSD لكاميرا Siyi A8 Mini عند ارتفاع 50م و75م و100م، ونحدد مقاس العلم (2م×1م) بالبيكسل وعرض الكادر على الأرض لتيم الـ Autonomous.",
        30, "7",
    ),
    (
        1, 3, "Step 1.3",
        "Dataset Strategy & Source Selection from Scratch (Team Decision)",
        "اختيار مصادر واستراتيجية الداتاسيت من الصفر (قرار جماعي)",
        "نتفق سوا على الكلاسات الأربعة ونقارن المصادر (تصوير درون صغير، داتاسيت جوية، صور مركبة)، ونكتب دليل Annotation موحّد وقائمة Hard Negatives عشان شغلنا كله يبقى واحد.",
        40, "10",
    ),
    # Stage 2
    (
        2, 1, "Step 2.1",
        "Dataset Collection, Annotation & Cross-Review (Dataset v1.0)",
        "جمع الصور وعمل Annotation ومراجعة الجودة سوا (Dataset v1.0)",
        "كلنا السبعة بنجمع الصور وننزل نصور سوا لو متاح، وبنشتغل على نفس المشروع لتسمية الصور بصيغة YOLO ومراجعة شغل بعض، وتقسيم Train 70% / Val 15% / Test 15% بدون تكرار.",
        35, "10",
    ),
    (
        2, 2, "Step 2.2",
        "Field Augmentation Pipeline & Grid Verification Together",
        "بناء واختبار بايبلاين الـ Augmentation الميداني سوا",
        "نطبّق سوا الدوران الكامل 0°–360° وتغيير الحجم وسطوع شمس الصحراء والظلال والـ Motion Blur و Mosaic/MixUp، ونفحص شبكة التحقق البصرية سوا للتأكد من مطابقة المربعات.",
        25, "8",
    ),
    (
        2, 3, "Step 2.3",
        "Joint Baseline YOLO Training & Error Analysis",
        "تدريب وتقييم أول موديل Baseline YOLO (تجارب مشتركة)",
        "نجرب سوا تدريب YOLOv8n و YOLOv11n بدقتي 640 و 1280، ونقارن mAP@0.5 والـ Confusion Matrix ونراجع الأخطاء سوا قبل المرحلة الجاية.",
        40, "9",
    ),
    # Stage 3
    (
        3, 1, "Step 3.1",
        "Small Object & Folded Flag Optimization (50-100m) Together",
        "تحسين كشف الأعلام الصغيرة والمطوية (ارتفاع 50–100م) سوا",
        "نجرّب سوا رفع imgsz=1280 و SAHI/Tiling ومقارنة YOLOv8s vs YOLOv11n، ونعمل جولة Hard-Negative Mining جماعية للأعلام المطوية والمظللة حتى نصل لدقة 90% فأكثر.",
        35, "12",
    ),
    (
        3, 2, "Step 3.2",
        "Siyi A8 Mini Practical Calibration Session Together",
        "معايرة كاميرا Siyi A8 Mini عملياً واستخراج الـ Intrinsics سوا",
        "نتجمع سوا بالكاميرا الفعلية ونصور 25–30 صورة Checkerboard ونشغّل cv2.calibrateCamera لحساب المصفوفة K ومعاملات التشوه والتأكد إن Reprojection Error أقل من 0.5 px.",
        25, "SYS-A",
    ),
    (
        3, 3, "Step 3.3",
        "Geo-referencing Math, Filtering & Unit Tests Together",
        "برمجة معادلات الـ Geo-referencing وفلاتر التنقية والاختبارات سوا",
        "نفهم ونكتب سوا التحويل من بيكسل (u,v) لمتجه الكاميرا ثم NED بزوايا Roll/Pitch/Yaw وإحداثيات WGS-84 مع فلتر RANSAC/Median واختبارات Unit Tests شاملة.",
        40, "SYS-A",
    ),
    # Stage 4
    (
        4, 1, "Step 4.1",
        "Model Export (ONNX/NCNN) & Pi 5 Stress Benchmark Together",
        "تصدير الموديل (ONNX / NCNN) واختبار السرعة على Raspberry Pi 5 سوا",
        "نصدر الموديل النهائي لصيغ ONNX و NCNN ونختبرها سوا على Pi 5 بعمل Stress Test للحرارة والمعالج والوصول لزمن معالجة 40ms فأقل لكل فريم (أكثر من 25 FPS).",
        35, "SYS-B",
    ),
    (
        4, 2, "Step 4.2",
        "Bufferless RTSP Stream Capture & Reconnect Testing Together",
        "تطوير واختبار سحب بث RTSP بدون تأخير (Bufferless Capture)",
        "نوصل كاميرا Siyi A8 Mini بالراسبيري باي عبر شبكة Ubiquiti ونطور Thread قراءة يحتفظ بأحدث فريم فقط بدون تراكم Buffer ونختبر إعادة الاتصال التلقائي سوا.",
        30, "SYS-B",
    ),
    (
        4, 3, "Step 4.3",
        "MAVLink Telemetry Sync & Servo Trigger Bench Test Together",
        "مزامنة قراءات MAVLink وتجربة أوامر الهدف والسيرفو سوا",
        "نسحب سوا رسائل GLOBAL_POSITION_INT و ATTITUDE بمعدل 20Hz فأكثر ونربطها زمنياً بالفريم، ونختبر إرسال إحداثي الهدف وأمر فتح السيرفو بأمان فوق 50م.",
        35, "SYS-B",
    ),
    # Stage 5
    (
        5, 1, "Step 5.1",
        "Unified Mission 2 State Machine & Blackbox Logger Together",
        "دمج الكود كله في Mission 2 State Machine ونظام التسجيل سوا",
        "نبني سوا الملف الرئيسي main_mission.py لحالات Survey -> Target Lock -> Approach & Hover -> Drop & RTL مع حفظ ملفات CSV/JSON وفيديو مسجل للمراجعة الجماعية.",
        40, "SYS-C",
    ),
    (
        5, 2, "Step 5.2",
        "Ground Control Station Vision Viewer (GCS) Together",
        "تجهيز واجهة المحطة الأرضية (GCS Vision Viewer) سوا",
        "نعمل سوا واجهة متابعة حية على لابتوب المحطة الأرضية تعرض الفريم، مربعات الأعلام الأربعة، إحداثيات الـ GPS لكل علم، مع استخراج سريع للإحداثيات للتحكيم.",
        25, "SYS-C",
    ),
    (
        5, 3, "Step 5.3",
        "SITL Simulation & 20-min Continuous Ground HIL Together",
        "تنفيذ كل تستات الـ SITL واختبار الأرض المتواصل 20 دقيقة (HIL) سوا",
        "نشغل سوا محاكاة ArduPilot SITL/Gazebo بخطأ أقل من 5 أمتار، وبعدها نجتمع ليوم اختبار أرضي شامل HIL بكل العتاد لمدة 20 دقيقة متواصلة فأكثر بالتنسيق مع باقي التيام.",
        35, "SYS-C",
    ),
    # Stage 6
    (
        6, 1, "Step 6.1",
        "Field Flight Day & Ground-Truth GPS Error Audit Together",
        "يوم التجارب الميدانية وقياس خطأ الـ GPS مقابل Ground Truth سوا",
        "ننزل سوا أرض الاختبار نفرد الأعلام 2م×1م ونسجل الـ Ground Truth GPS، ونطير على ارتفاع 50م و60م و80م ونضبط الإزاحات حتى ينزل الخطأ لأقل من 15 متراً.",
        40, "SYS-C",
    ),
    (
        6, 2, "Step 6.2",
        "Precision Airdrop Timing & Wind Calibration Together",
        "ضبط توقيت ومعايرة إسقاط الشحنة (دقة أقل من 5 أمتار) سوا",
        "نجرب سوا إسقاط أوزان تجريبية من ارتفاع 50 متراً فأكثر ونحسب زمن السقوط الحر وتعويض الرياح واستجابة السيرفو حتى تهبط الشحنة داخل دائرة أقل من 5 أمتار.",
        30, "SYS-C",
    ),
    (
        6, 3, "Step 6.3",
        "PDR/CDR Reports, FRR Flight Video & v1.0 Code Freeze Together",
        "كتابة تقارير PDR/CDR ومونتاج فيديو FRR وتجميد الكود (v1.0) سوا",
        "نكتب ونراجع فقرات الـ CV في تقارير PDR و CDR سوا، ونجمع لقطات الطيران لمونتاج فيديو الـ FRR وسلايدات العرض، ونصدر نسخة Release v1.0-flight-ready على GitHub.",
        30, "SYS-C",
    ),
]


def _ensure_column(conn, table: str, column: str, ddl_suffix: str) -> None:
    if is_postgres():
        conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {ddl_suffix}")
    else:
        cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_suffix}")


def _backfill_sync_uids(conn) -> None:
    for table in ("task_submissions", "comments", "direct_messages", "announcements"):
        rows = conn.execute(f"SELECT id FROM {table} WHERE sync_uid IS NULL OR sync_uid = ''").fetchall()
        for r in rows:
            conn.execute(f"UPDATE {table} SET sync_uid = ? WHERE id = ?", (new_sync_uid(), r["id"]))


def _migrate_to_unified_stages_if_needed(conn) -> None:
    """Idempotently upgrades older Squad/Individual seeded project_stages/tasks to Unified One-Team Steps."""
    now = utc_now()
    # Always ensure team_structure_mode is unified
    conn.execute(
        "INSERT INTO app_settings (key, value) VALUES ('team_structure_mode', 'unified') "
        "ON CONFLICT(key) DO UPDATE SET value = 'unified'"
    )
    # Clear timestamps on untouched default records so fresh laptops never overwrite remote cloud progress
    conn.execute(
        "UPDATE member_topic_progress SET updated_at = '' "
        "WHERE status = 'not_started' AND submission_link = '' AND submission_note = '' AND review_status = 'none' AND instructor_feedback = ''"
    )
    conn.execute(
        "UPDATE project_tasks SET updated_at = '' WHERE status = 'todo' AND progress_pct = 0"
    )

    # Update stage titles/objectives/KPIs cleanly
    stage_id_by_num: dict[int, int] = {}
    for s in UNIFIED_STAGES:
        s_num = s[0]
        row = conn.execute("SELECT id FROM project_stages WHERE stage_number = ?", (s_num,)).fetchone()
        if row:
            stage_id_by_num[s_num] = row["id"]
            conn.execute(
                """
                UPDATE project_stages
                SET title = ?, title_ar = ?, month_label = ?, week_range = ?,
                    weight_pct = ?, objective_ar = ?, acceptance_kpi = ?
                WHERE id = ?
                """,
                (s[1], s[2], s[3], s[4], s[5], s[6], s[7], row["id"]),
            )

    # Check if tasks still use legacy S1-T1 codes or need unified update
    has_legacy = conn.execute("SELECT COUNT(*) AS cnt FROM project_tasks WHERE code = 'S1-T1'").fetchone()["cnt"]
    if has_legacy:
        mod_rows = conn.execute("SELECT id, module_code FROM roadmap_modules").fetchall()
        module_ids = {r["module_code"]: r["id"] for r in mod_rows}
        lead_row = conn.execute("SELECT id FROM users WHERE role = 'lead'").fetchone()
        default_owner_id = lead_row["id"] if lead_row else 1

        for stage_num, step_order, code, title, title_ar, desc_ar, weight_pct, mod_code in UNIFIED_TASKS:
            st_id = stage_id_by_num.get(stage_num)
            if not st_id:
                continue
            legacy_code = f"S{stage_num}-T{step_order}"
            conn.execute(
                """
                UPDATE project_tasks
                SET code = ?, title = ?, title_ar = ?, description_ar = ?,
                    weight_pct = ?, squad_id = 'unified_team',
                    squad_label_ar = 'فريق واحد: كلنا الـ 7 معاً',
                    individual_owner_id = ?, parallel_module_id = ?
                WHERE stage_id = ? AND step_order = ? AND (code = ? OR code = ?)
                """,
                (
                    code, title, title_ar, desc_ar, weight_pct,
                    default_owner_id, module_ids.get(mod_code),
                    st_id, step_order, legacy_code, code,
                ),
            )


def init_and_seed() -> None:
    conn = get_connection()
    pk_auto = "SERIAL PRIMARY KEY" if is_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"
    try:
        for stmt in SCHEMA_STATEMENTS:
            conn.execute(stmt.format(PK_AUTO=pk_auto))
        conn.commit()

        # Safe column migrations for existing DBs
        _ensure_column(conn, "member_topic_progress", "reviewed_at", "TEXT NOT NULL DEFAULT ''")
        for tbl in ("task_submissions", "comments", "direct_messages", "announcements"):
            _ensure_column(conn, tbl, "sync_uid", "TEXT NOT NULL DEFAULT ''")
        _backfill_sync_uids(conn)
        conn.commit()

        user_count = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        if user_count > 0:
            _migrate_to_unified_stages_if_needed(conn)
            conn.commit()
            return

        now = utc_now()

        # 1. App settings
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?)",
            ("team_structure_mode", "unified"),
        )

        # 2. Seed Users (Instructor + 7 CV Team Members)
        seed_users = [
            (
                "Eng. Asmaa Ibrahim",
                "م. أسماء إبراهيم (المعيدة المشرفة)",
                "asmaa.ibrahim@orbit.local",
                "Asmaa@2026",
                "instructor",
                "supervision",
                "الإشراف والمتابعة الأكاديمية",
                "Supervising Instructor / TA",
                "المشرفة الأكاديمية ومراجعة المراحل",
                "#7c3aed",
            ),
            (
                "Osama",
                "أسامة",
                "osama@orbit.local",
                "Orbit@2026",
                "lead",
                "unified_team",
                "فريق واحد: كلنا الـ 7 معاً",
                "CV Engineer & Team Coordinator",
                "عضو تيم CV ومنسق الفريق",
                "#2563eb",
            ),
            (
                "Morshid",
                "مرشد",
                "morshid@orbit.local",
                "Orbit@2026",
                "member",
                "unified_team",
                "فريق واحد: كلنا الـ 7 معاً",
                "CV Engineer",
                "مهندس Computer Vision",
                "#0891b2",
            ),
            (
                "Arwa",
                "أروى",
                "arwa@orbit.local",
                "Orbit@2026",
                "member",
                "unified_team",
                "فريق واحد: كلنا الـ 7 معاً",
                "CV Engineer",
                "مهندسة Computer Vision",
                "#db2777",
            ),
            (
                "Hend",
                "هند",
                "hend@orbit.local",
                "Orbit@2026",
                "member",
                "unified_team",
                "فريق واحد: كلنا الـ 7 معاً",
                "CV Engineer",
                "مهندسة Computer Vision",
                "#e11d48",
            ),
            (
                "Samy",
                "سامي",
                "samy@orbit.local",
                "Orbit@2026",
                "member",
                "unified_team",
                "فريق واحد: كلنا الـ 7 معاً",
                "CV Engineer",
                "مهندس Computer Vision",
                "#059669",
            ),
            (
                "Abdelhamid",
                "عبدالحميد",
                "abdelhamid@orbit.local",
                "Orbit@2026",
                "member",
                "unified_team",
                "فريق واحد: كلنا الـ 7 معاً",
                "CV Engineer",
                "مهندس Computer Vision",
                "#d97706",
            ),
            (
                "Rewan",
                "روان",
                "rewan@orbit.local",
                "Orbit@2026",
                "member",
                "unified_team",
                "فريق واحد: كلنا الـ 7 معاً",
                "CV Engineer",
                "مهندسة Computer Vision",
                "#4f46e5",
            ),
        ]

        user_ids: dict[str, int] = {}
        for (
            name, arabic_name, email, plain_pw, role,
            squad_id, squad_name, ind_title, ind_ar, color,
        ) in seed_users:
            row = conn.execute(
                """
                INSERT INTO users (
                    name, arabic_name, email, password_hash, role,
                    squad_id, squad_name, individual_role_title, individual_role_ar,
                    avatar_color, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                RETURNING id
                """,
                (
                    name, arabic_name, email, hash_password(plain_pw), role,
                    squad_id, squad_name, ind_title, ind_ar, color, now,
                ),
            ).fetchone()
            user_ids[name] = row["id"]

        # 3. Seed 6 Unified Stages
        stage_ids: dict[int, int] = {}
        for s in UNIFIED_STAGES:
            row = conn.execute(
                """
                INSERT INTO project_stages (
                    stage_number, title, title_ar, month_label, week_range,
                    weight_pct, objective_ar, acceptance_kpi
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                RETURNING id
                """,
                s,
            ).fetchone()
            stage_ids[s[0]] = row["id"]

        # 4. Seed Roadmap Modules & Exact Subtopics
        modules_data: list[dict[str, Any]] = [
            {
                "code": "1-3",
                "title": "OOP & Python Engineering Foundations",
                "title_ar": "البرمجة كائنية التوجه (OOP) وهيكلة الأكواد",
                "track_type": "core_roadmap",
                "month_num": 1,
                "week_range": "الأسبوع 1",
                "linked_stage": 1,
                "parallel_note_ar": "تتطبق فوراً في تقسيم كود المشروع لـ Classes منظمة (Detector / Stream / Geo / MAVLink) وتنظيم الـ GitHub Repo.",
                "resources": [
                    {"label": "Codezilla | OOP", "url": "https://www.youtube.com/watch?v=A9kSngn7254"},
                    {"label": "OOP Full Playlist", "url": "https://www.youtube.com/playlist?list=PLtGOJcWqvbqePpE7IWDRTDXo_jjGvJsRA"},
                ],
                "topics": [
                    "Classes & Objects in Python",
                    "Attributes, Methods & __init__ Constructor",
                    "Encapsulation & Clean Module Separation",
                    "Inheritance & Polymorphism",
                    "Git/GitHub Branching & Modular Code Structure",
                ],
            },
            {
                "code": "4",
                "title": "Machine Learning Algorithms",
                "title_ar": "خوارزميات تعلم الآلة وتقييم النماذج (ML)",
                "track_type": "core_roadmap",
                "month_num": 1,
                "week_range": "الأسبوع 1 – 2",
                "linked_stage": 1,
                "parallel_note_ar": "أساسي لفهم تقسيم الداتاسيت (Train/Val/Test) ومنع تسرب البيانات والـ Overfitting قبل تدريب أي موديل للأعلام.",
                "resources": [
                    {"label": "Machine Learning Tutorial for Beginners", "url": "https://www.youtube.com/watch?v=SkvBO4ROl3Q"},
                    {"label": "ML Algorithms Playlist", "url": "https://youtube.com/playlist?list=PL9ooVrP1hQOEPjeOixXeBo1qFaVQRdivC&si=Uo_MNnHezEzSJWEy"},
                    {"label": "Evaluating ML Models and Performance", "url": "https://www.youtube.com/watch?v=hikqGaxORc4"},
                ],
                "topics": [
                    "k-nearest neighbors",
                    "Linear regression",
                    "logistic regression",
                    "decision trees",
                    "Random Forest",
                    "overfitting and underfitting",
                    "train/validation/test split",
                    "model evaluation",
                ],
            },
            {
                "code": "5",
                "title": "Neural Network Fundamentals",
                "title_ar": "أساسيات الشبكات العصبية (Neural Networks)",
                "track_type": "core_roadmap",
                "month_num": 1,
                "week_range": "الأسبوع 2",
                "linked_stage": 2,
                "parallel_note_ar": "يساعدك تفهم منحنيات التدريب (Loss Curves) وضبط الـ Epochs وـ Batch Size أثناء تدريب موديل كشف الأعلام.",
                "resources": [
                    {"label": "Neural Network Fundamentals", "url": "https://www.youtube.com/watch?v=RygUW-g7_mM"},
                ],
                "topics": [
                    "Perceptron",
                    "layers and weights",
                    "activation functions",
                    "forward propagation",
                    "loss functions",
                    "backpropagation",
                    "gradient descent",
                    "epochs and batches",
                ],
            },
            {
                "code": "6",
                "title": "Convolutional Neural Networks (CNNs)",
                "title_ar": "الشبكات الالتفافية والتعلم بالنقل (CNNs & Transfer Learning)",
                "track_type": "core_roadmap",
                "month_num": 1,
                "week_range": "الأسبوع 2 – 3",
                "linked_stage": 2,
                "parallel_note_ar": "ده الأساس اللي مبني عليه YOLO؛ بتستفيد منه في اختيار Backbone مناسب واستخدام Transfer Learning على داتاسيت الأعلام.",
                "resources": [
                    {"label": "ML-DL Roadmap (GitHub)", "url": "https://github.com/h9-tect/ML-DL_Roadmap./tree/main#5-machine-learning-fundamentals"},
                    {"label": "DAIR-AI ML YouTube Courses", "url": "https://github.com/dair-ai/ML-YouTube-Courses"},
                ],
                "topics": [
                    "Convolution",
                    "kernels and filters",
                    "stride and padding",
                    "feature maps",
                    "pooling",
                    "fully connected layers",
                    "CNN training",
                    "transfer learning introduction",
                ],
            },
            {
                "code": "7",
                "title": "Digital Images",
                "title_ar": "تمثيل الصور الرقمية ونظام الإحداثيات (Digital Images)",
                "track_type": "core_roadmap",
                "month_num": 1,
                "week_range": "الأسبوع 3",
                "linked_stage": 2,
                "parallel_note_ar": "مربوط مباشرة مع التعامل مع فريمات كاميرا Siyi A8 Mini وتحويل الألوان BGR/RGB وحساب إحداثيات البيكسل (u, v) ومقاسات الـ Resize.",
                "resources": [
                    {"label": "OpenCV For Beginners (Playlist)", "url": "https://www.youtube.com/playlist?list=PLO1D3YWS7ep3Pfjls3LjBtp5XdvGpBD6Z"},
                    {"label": "Reading Images, Splitting Channels, Resizing", "url": "https://www.youtube.com/watch?v=yj40XoUqo70"},
                    {"label": "Image Basics, Resize, Crop & Channel Conversion", "url": "https://www.youtube.com/watch?v=mqGI_Fej-ho"},
                ],
                "topics": [
                    "Image representation",
                    "pixels and resolution",
                    "color channels",
                    "RGB, BGR and HSV",
                    "image coordinates",
                    "image resizing and interpolation",
                    "basic camera/image concepts",
                ],
            },
            {
                "code": "8",
                "title": "Image Processing Techniques",
                "title_ar": "تقنيات معالجة الصور والفلاتر (OpenCV)",
                "track_type": "core_roadmap",
                "month_num": 1,
                "week_range": "الأسبوع 3 – 4",
                "linked_stage": 2,
                "parallel_note_ar": "بتطبقه في تحسين وضوح الصور تحت شمس الصحراء، ومحاكاة الـ Blur والضوضاء في الـ Augmentation، وكشف الحواف للمعايرة.",
                "resources": [
                    {"label": "OpenCV Tutorial | Full Course with Python", "url": "https://www.youtube.com/watch?v=yQu_3e7MAr0"},
                ],
                "topics": [
                    "Smoothing and filtering",
                    "Gaussian blur",
                    "sharpening",
                    "thresholding",
                    "edge detection",
                    "contours",
                    "morphology",
                    "noise and illumination effects",
                ],
            },
            {
                "code": "5-8-P",
                "title": "Projects (Modules 5–6–7–8 Parallel Practice)",
                "title_ar": "تطبيق مشاريع عملية بالتوازي (Checkpoint 5-8)",
                "track_type": "core_roadmap",
                "month_num": 1,
                "week_range": "الأسبوع 4",
                "linked_stage": 2,
                "parallel_note_ar": "نقطة تفتيش عملية قبل الدخول في YOLO الثقيل: كل عضو يطبق سكريبت/نوتبوك عملي على صور تجريبية.",
                "resources": [
                    {"label": "Deep Learning Projects (Playlist)", "url": "https://www.youtube.com/playlist?list=PLfFghEzKVmjvyT7wdfDJSHhS0FdF8jd-U"},
                ],
                "topics": [
                    "Apply DL + OpenCV mini project in parallel",
                    "Build preprocessing & visualization notebook",
                    "Verify end-to-end training & inference flow",
                ],
            },
            {
                "code": "9",
                "title": "YOLO Architecture & Baseline Training",
                "title_ar": "معمارية YOLO وتدريب الموديل المبدئي",
                "track_type": "core_roadmap",
                "month_num": 2,
                "week_range": "الأسبوع 4 – 5",
                "linked_stage": 2,
                "parallel_note_ar": "يتطبق مباشرة على Baseline Flag Detector في Stage 2 مع Ultralytics YOLO ومراقبة mAP و Confusion Matrix.",
                "resources": [
                    {"label": "Ultralytics Academy", "url": "https://academy.ultralytics.com/"},
                    {"label": "YOLO Architecture Explained", "url": "https://www.youtube.com/watch?v=MmYyO2aKt5I"},
                    {"label": "Full YOLO & Object Detection from Scratch", "url": "https://www.youtube.com/watch?v=N3adGK66myE"},
                ],
                "topics": [
                    "YOLO workflow",
                    "backbone, neck and detection head",
                    "feature extraction",
                    "pretrained weights",
                    "transfer learning",
                    "dataset configuration",
                    "training and validation",
                ],
            },
            {
                "code": "10",
                "title": "Dataset Collection, Annotation & Augmentation",
                "title_ar": "اختيار وتجميع الداتاسيت والـ Annotation وـ Augmentation",
                "track_type": "core_roadmap",
                "month_num": 2,
                "week_range": "الأسبوع 2 – 6 (مستمر)",
                "linked_stage": 2,
                "parallel_note_ar": "القلب الفعلي لاختيار الداتاسيت: تصميم الفئات (علم مصر vs الأعلام الأخرى)، الـ Hard Negatives على الرمال، وتأثيرات الإضاءة والزاوية.",
                "resources": [
                    {"label": "YoloV1 [Architecture, Loss, Limitations] بالعربي", "url": "https://www.youtube.com/watch?v=vf_aO10THyU"},
                    {"label": "Mosaic, MixUp & Data Augmentations in YOLO", "url": "https://www.youtube.com/watch?v=e-TwqFtay90"},
                ],
                "topics": [
                    "Dataset design",
                    "Egyptian flag vs. other flags",
                    "annotation formats",
                    "train/validation/test split",
                    "rotation",
                    "scale",
                    "perspective",
                    "brightness/contrast",
                    "blur",
                    "occlusion",
                    "hard negatives",
                ],
            },
            {
                "code": "12",
                "title": "Small Object Detection",
                "title_ar": "كشف الأجسام الصغيرة (ارتفاع 50–100 متر)",
                "track_type": "core_roadmap",
                "month_num": 2,
                "week_range": "الأسبوع 5 – 7",
                "linked_stage": 3,
                "parallel_note_ar": "حاسم جداً للمسابقة! على ارتفاع 100م العلم 2×1م بيبقى ~24×47 بيكسل، وهنا بنحل موازنة دقة الصورة vs سرعة Raspberry Pi 5.",
                "resources": [
                    {"label": "Build an Object Detector for Any Game Using YOLO", "url": "https://www.youtube.com/watch?v=RSXgyDf2ALo"},
                    {"label": "YOLOv8 Full Tutorial (Detection/Seg/Pose)", "url": "https://www.youtube.com/watch?v=Z-65nqxUdl4"},
                ],
                "topics": [
                    "Why small objects are difficult",
                    "pixel footprint",
                    "input resolution",
                    "multi-scale features",
                    "feature pyramids",
                    "object-size distribution",
                    "image resizing trade-offs",
                ],
            },
            {
                "code": "13",
                "title": "Advanced Detection: Rotation & Partial Visibility",
                "title_ar": "الكشف المتقدم: الدوران والالتفاف والطيّ الجزئي",
                "track_type": "core_roadmap",
                "month_num": 2,
                "week_range": "الأسبوع 7 – 8",
                "linked_stage": 3,
                "parallel_note_ar": "يضمن ثبات الكشف لما العلم يتطبق من الهواء أو يتغطى جزئياً بظل الدرون أو تتغير زاوية الطيران.",
                "resources": [],
                "topics": [
                    "Rotation robustness",
                    "oriented bounding boxes (OBB)",
                    "instance segmentation",
                    "partial occlusion",
                    "folded/deformed objects",
                    "hard-negative mining",
                ],
            },
            {
                "code": "SYS-A",
                "title": "Systems Bridge A: Camera Calibration & Geo-referencing",
                "title_ar": "مسار الأنظمة (أ): معايرة الكاميرا وتحويل البيكسل لإحداثيات GPS",
                "track_type": "systems_bridge",
                "month_num": 2,
                "week_range": "الأسبوع 5 – 7",
                "linked_stage": 3,
                "parallel_note_ar": "تطبيق جماعي لتحويل مخرجات YOLO من بيكسل (u,v) إلى خطوط طول وعرض بدقة أقل من 15 متر.",
                "resources": [
                    {"label": "OpenCV Camera Calibration Docs", "url": "https://docs.opencv.org/4.x/dc/dbb/tutorial_py_calibration.html"},
                ],
                "topics": [
                    "Camera intrinsic matrix (fx, fy, cx, cy) & distortion",
                    "Euler angles (Roll, Pitch, Yaw) & Body-to-NED rotation",
                    "Ray-plane ground intersection (H AGL) & WGS84 GPS",
                    "Multi-frame RANSAC & Median outlier filtering",
                ],
            },
            {
                "code": "SYS-B",
                "title": "Systems Bridge B: Edge Inference (Pi 5), RTSP & MAVLink",
                "title_ar": "مسار الأنظمة (ب): تشغيل الموديل على Pi 5 وسحب البث وـ MAVLink",
                "track_type": "systems_bridge",
                "month_num": 2,
                "week_range": "الأسبوع 7 – 9",
                "linked_stage": 4,
                "parallel_note_ar": "تطبيق جماعي لضغط الموديل (ONNX/NCNN) وتوصيل كاميرا Siyi A8 Mini بالـ Raspberry Pi 5 وإرسال أوامر الإسقاط لـ Pixhawk.",
                "resources": [
                    {"label": "Ultralytics Export (ONNX / NCNN)", "url": "https://docs.ultralytics.com/modes/export/"},
                    {"label": "PyMAVLink Documentation", "url": "https://mavlink.io/en/mavgen_python/"},
                ],
                "topics": [
                    "Export YOLO to ONNX & NCNN and benchmark on Pi 5",
                    "Low-latency threaded RTSP capture (Siyi A8 Mini)",
                    "Synchronize frame timestamps with MAVLink Telemetry",
                    "Guided waypoint & servo release commands (DO_SET_SERVO)",
                ],
            },
            {
                "code": "SYS-C",
                "title": "Systems Bridge C: SITL Simulation, HIL & Field Validation",
                "title_ar": "مسار الأنظمة (ج): المحاكاة (SITL) والتجارب الميدانية والتوثيق",
                "track_type": "systems_bridge",
                "month_num": 3,
                "week_range": "الأسبوع 9 – 12",
                "linked_stage": 5,
                "parallel_note_ar": "ربط كامل بين الكود والطيران الفعلي: محاكاة Mission 2، اختبار أرضي 20 دقيقة، وتحليل خطأ الطيران الميداني.",
                "resources": [
                    {"label": "ArduPilot SITL Overview", "url": "https://ardupilot.org/dev/docs/sitl-simulator-software-in-the-loop.html"},
                ],
                "topics": [
                    "Mission 2 State Machine (Survey -> Lock -> Drop -> RTL)",
                    "ArduPilot SITL / Gazebo closed-loop testing",
                    "20-min continuous Ground HIL stress test",
                    "Field GPS Ground-Truth error analysis & Airdrop tuning",
                ],
            },
        ]

        module_ids: dict[str, int] = {}
        all_topic_ids: list[int] = []
        for idx, m in enumerate(modules_data, start=1):
            mod_row = conn.execute(
                """
                INSERT INTO roadmap_modules (
                    module_code, title, title_ar, track_type, month_num,
                    week_range, linked_stage_id, parallel_note_ar, resources_json, sort_order
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                RETURNING id
                """,
                (
                    m["code"], m["title"], m["title_ar"], m["track_type"], m["month_num"],
                    m["week_range"], stage_ids[m["linked_stage"]], m["parallel_note_ar"],
                    json.dumps(m["resources"], ensure_ascii=False), idx,
                ),
            ).fetchone()
            mod_id = mod_row["id"]
            module_ids[m["code"]] = mod_id
            for t_idx, topic_title in enumerate(m["topics"], start=1):
                t_row = conn.execute(
                    "INSERT INTO roadmap_topics (module_id, title, sort_order) VALUES (?, ?, ?) RETURNING id",
                    (mod_id, topic_title, t_idx),
                ).fetchone()
                all_topic_ids.append(t_row["id"])

        member_names = ["Osama", "Morshid", "Arwa", "Hend", "Samy", "Abdelhamid", "Rewan"]
        for m_name in member_names:
            uid = user_ids[m_name]
            for tid in all_topic_ids:
                conn.execute(
                    """
                    INSERT INTO member_topic_progress (
                        user_id, topic_id, status, submission_link, submission_note,
                        review_status, instructor_feedback, updated_at, reviewed_at
                    ) VALUES (?, ?, 'not_started', '', '', 'none', '', '', '')
                    """,
                    (uid, tid),
                )

        default_owner_id = user_ids["Osama"]
        for stage_num, step_order, code, title, title_ar, desc_ar, weight_pct, mod_code in UNIFIED_TASKS:
            conn.execute(
                """
                INSERT INTO project_tasks (
                    stage_id, step_order, code, title, title_ar, description_ar,
                    weight_pct, status, progress_pct, squad_id, squad_label_ar,
                    individual_owner_id, parallel_module_id, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'todo', 0, 'unified_team', 'فريق واحد: كلنا الـ 7 معاً', ?, ?, '')
                """,
                (
                    stage_ids[stage_num], step_order, code, title, title_ar, desc_ar,
                    weight_pct, default_owner_id, module_ids[mod_code],
                ),
            )

        asmaa_id = user_ids["Eng. Asmaa Ibrahim"]
        conn.execute(
            """
            INSERT INTO announcements (sync_uid, author_id, title, body, priority, created_at)
            VALUES (?, ?, ?, ?, 'important', ?)
            """,
            (
                "seed_ann_1",
                asmaa_id,
                "انطلاق خطة الـ 3 شهور — تيم الـ Computer Vision (فريق واحد)",
                "أهلاً يا شباب! شغالين كلنا كفريق واحد في كل مراحل المشروع سوا بالتوازي مع الـ Roadmap. أي خطوة تخلصوها ارفعوا تحتها لينك الـ GitHub أو الشغل العملي عشان أراجعها معاكم أول بأول.",
                now,
            ),
        )

        for m_name in member_names:
            uid = user_ids[m_name]
            conn.execute(
                """
                INSERT INTO direct_messages (sync_uid, sender_id, recipient_id, body, is_read, created_at)
                VALUES (?, ?, ?, ?, 0, ?)
                """,
                (
                    f"seed_welcome_{uid}",
                    asmaa_id,
                    uid,
                    f"أهلاً يا {m_name}! أول ما تبدأ في الأسبوع الأول من الـ Roadmap أو تجهيز المرحلة الأولى مع الفريق، ابعتلي هنا لو وقف معاك أي جزء أو ارفع اللينك للمراجعة.",
                    now,
                ),
            )

        conn.commit()
    finally:
        conn.close()
