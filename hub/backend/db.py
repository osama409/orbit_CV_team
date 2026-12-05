"""
Database initialization, schema, and seed data for ORBIT CV Command Hub.
Supports BOTH:
  - PostgreSQL (via psycopg when DATABASE_URL env var is set, e.g. Neon/Supabase on Hugging Face Spaces)
  - Local SQLite (default when DATABASE_URL is not set)
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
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
    """Convert SQLite '?' placeholders to psycopg '%s' without touching single-quoted literals."""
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
    """Wraps a psycopg3 connection so existing '?' parameterized SQL works cleanly on PostgreSQL."""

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
        author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        priority TEXT NOT NULL DEFAULT 'normal' CHECK(priority IN ('normal', 'important')),
        created_at TEXT NOT NULL
    )
    """,
]


def init_and_seed() -> None:
    conn = get_connection()
    pk_auto = "SERIAL PRIMARY KEY" if is_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"
    try:
        for stmt in SCHEMA_STATEMENTS:
            conn.execute(stmt.format(PK_AUTO=pk_auto))
        conn.commit()

        user_count = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        if user_count > 0:
            return

        now = utc_now()

        # 1. App settings (dual-mode toggle default: squad)
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?)",
            ("team_structure_mode", "squad"),
        )

        # 2. Seed Users (Instructor + 7 CV Team Members with real Email + Password)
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
                "squad_ai",
                "Squad 1: AI & Detection",
                "Team Lead & Mission Pipeline Integration",
                "قائد الفريق ودمج الـ Pipeline والـ State Machine",
                "#2563eb",
            ),
            (
                "Morshid",
                "مرشد",
                "morshid@orbit.local",
                "Orbit@2026",
                "member",
                "squad_ai",
                "Squad 1: AI & Detection",
                "Dataset Curation, Labeling & Hard Negatives",
                "مسؤول اختيار الداتاسيت والـ Labeling وـ Hard Negatives",
                "#0891b2",
            ),
            (
                "Arwa",
                "أروى",
                "arwa@orbit.local",
                "Orbit@2026",
                "member",
                "squad_ai",
                "Squad 1: AI & Detection",
                "Image Processing, Augmentation & Small Objects",
                "معالجة الصور والـ Augmentation وكشف الأجسام الصغيرة",
                "#db2777",
            ),
            (
                "Hend",
                "هند",
                "hend@orbit.local",
                "Orbit@2026",
                "member",
                "squad_ai",
                "Squad 1: AI & Detection",
                "YOLO Training, Model Tuning & Rotation/OBB",
                "تدريب موديلات YOLO والمقارنة ومعالجة الالتفاف والطيّ",
                "#e11d48",
            ),
            (
                "Samy",
                "سامي",
                "samy@orbit.local",
                "Orbit@2026",
                "member",
                "squad_systems",
                "Squad 2: Geo-ref & Systems",
                "Camera Calibration, Geo-ref Math & Filtering",
                "معايرة الكاميرا ومعادلات الـ GPS وفلاتر التنقية",
                "#059669",
            ),
            (
                "Abdelhamid",
                "عبدالحميد",
                "abdelhamid@orbit.local",
                "Orbit@2026",
                "member",
                "squad_systems",
                "Squad 2: Geo-ref & Systems",
                "Pi 5 Edge Export, RTSP Stream & MAVLink Bridge",
                "تشغيل الموديل على Pi 5 وسحب البث وربط MAVLink",
                "#d97706",
            ),
            (
                "Rewan",
                "روان",
                "rewan@orbit.local",
                "Orbit@2026",
                "member",
                "squad_systems",
                "Squad 2: Geo-ref & Systems",
                "SITL Simulation, GCS Viewer, Field Logs & Docs",
                "محاكاة SITL وواجهة المحطة الأرضية وتوثيق الاختبارات",
                "#4f46e5",
            ),
        ]

        user_ids: dict[str, int] = {}
        for (
            name,
            arabic_name,
            email,
            plain_pw,
            role,
            squad_id,
            squad_name,
            ind_title,
            ind_ar,
            color,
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
                    name,
                    arabic_name,
                    email,
                    hash_password(plain_pw),
                    role,
                    squad_id,
                    squad_name,
                    ind_title,
                    ind_ar,
                    color,
                    now,
                ),
            ).fetchone()
            user_ids[name] = row["id"]

        # 3. Seed 6 Project Stages (3 Months / 12 Weeks — Fresh Start, Dataset Not Chosen Yet)
        stages = [
            (
                1,
                "Setup, GitHub Workflow & Dataset Strategy Selection",
                "المرحلة 1: التأسيس وتنظيم GitHub واختيار استراتيجية الداتاسيت",
                "الشهر 1 (Month 1)",
                "الأسبوع 1 – 2",
                15,
                "تجهيز بيئة البرمجة والعمل الجماعي على GitHub، ودراسة متطلبات التصوير من ارتفاع 50–100 متر، واختيار مصادر الداتاسيت المناسبة للأعلام.",
                "Repo مهيأ للـ 7 أعضاء + وثيقة اختيار الداتاسيت ومواصفات الـ GSD المعتمدة",
            ),
            (
                2,
                "Dataset Collection, Annotation, Augmentation & Baseline YOLO",
                "المرحلة 2: تجميع الداتاسيت، الـ Annotation، وتدريب أول موديل YOLO",
                "الشهر 1 (Month 1)",
                "الأسبوع 3 – 4",
                20,
                "بناء أول داتاسيت حقيقية/مركّبة بالمعايير المختارة وتنظيف الـ Labels، وتدريب Baseline YOLO لتمييز العلم المصري عن باقي الأعلام.",
                "Dataset v1.0 نظيفة + Baseline Model يحقق mAP@0.5 >= 80% مبدئياً",
            ),
            (
                3,
                "Small Object Tuning, Camera Calibration & Geo-referencing",
                "المرحلة 3: تحسين الأجسام الصغيرة + معايرة الكاميرا وحساب الـ GPS",
                "الشهر 2 (Month 2)",
                "الأسبوع 5 – 7",
                20,
                "رفع دقة الكشف للأعلام الصغيرة (24-95 بيكسل) والمطوية، ومعايرة كاميرا Siyi A8 Mini وبناء معادلات تحويل البيكسل لـ GPS مع فلاتر استبعاد القراءات الشاذة.",
                "mAP@0.5 >= 90% + خطأ Geo-referencing < 5m في الاختبارات الحسابية والمحاكاة",
            ),
            (
                4,
                "Edge Optimization (Pi 5), RTSP Stream & MAVLink Bridge",
                "المرحلة 4: تسريع الموديل على Pi 5 وسحب البث وربط الـ MAVLink",
                "الشهر 2 (Month 2)",
                "الأسبوع 7 – 9",
                15,
                "تصدير الموديل لصيغ سريعة (ONNX/NCNN) على Raspberry Pi 5، وسحب ستريم RTSP من الكاميرا بدون لاج، ومزامنة الفريمات مع قراءات الفلايت كنترول.",
                "سرعة المعالجة <= 40ms/frame (>25 FPS) + اتصال مستقر MAVLink & RTSP",
            ),
            (
                5,
                "Full Pipeline, Mission State Machine & SITL/HIL Simulation",
                "المرحلة 5: دمج المنظومة بالكامل واختبارات المحاكاة والـ HIL",
                "الشهر 3 (Month 3)",
                "الأسبوع 9 – 10",
                15,
                "تجميع كود الرؤية مع الـ Geo-ref والـ MAVLink في State Machine متكاملة لـ Mission 2، واختبارها في محاكاة ArduPilot SITL/Gazebo ثم اختبار أرضي متواصل.",
                "تشغيل HIL متواصل 20 دقيقة بدون تعليق + نجاح دورة Mission 2 كاملة في SITL",
            ),
            (
                6,
                "Field Flight Trials, Precision Airdrop & Official Deliverables",
                "المرحلة 6: التجارب الميدانية ومعايرة الإسقاط والتسليم النهائي",
                "الشهر 3 (Month 3)",
                "الأسبوع 11 – 12",
                15,
                "تنفيذ اختبارات طيران حقيقية على ارتفاعات 50–80م وقياس الخطأ الفعلي مقابل GPS حقيقي، وضبط توقيت إسقاط الشحنة، وتجميد الكود وتوثيق التقارير والفيديو.",
                "خطأ GPS ميداني < 15m (الهدف < 20m) + دقة إسقاط < 5m + جاهزية FRR/CDR",
            ),
        ]

        stage_ids: dict[int, int] = {}
        for s in stages:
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

        # 4. Seed Roadmap Modules & Exact Subtopics (Core Roadmap from User + Parallel Systems Bridge)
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
                "parallel_note_ar": "مكمل ضروري للرود ماب (خاصة لـ Squad 2) لتحويل مخرجات YOLO من بيكسل (u,v) إلى خطوط طول وعرض بدقة < 15 متر.",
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
                "parallel_note_ar": "تطبيق عملي لضغط الموديل (ONNX/NCNN) وتوصيل كاميرا Siyi A8 Mini بالـ Raspberry Pi 5 وإرسال أوامر الإسقاط لـ Pixhawk.",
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
                    m["code"],
                    m["title"],
                    m["title_ar"],
                    m["track_type"],
                    m["month_num"],
                    m["week_range"],
                    stage_ids[m["linked_stage"]],
                    m["parallel_note_ar"],
                    json.dumps(m["resources"], ensure_ascii=False),
                    idx,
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
                        review_status, instructor_feedback, updated_at
                    ) VALUES (?, ?, 'not_started', '', '', 'none', '', ?)
                    """,
                    (uid, tid, now),
                )

        tasks_data = [
            (
                1, 1, "S1-T1",
                "GitHub Repo & Branching Workflow Setup",
                "تجهيز GitHub Repo وقواعد العمل المشترك",
                "إنشاء مستودع المشروع وتقسيم الفروع (main / dev / feature) وإعداد بيئة بايثون والمكتبات لكل عضو.",
                30, "squad_ai", "Squad 1 + Squad 2 (مشترك)", "Osama", "1-3",
            ),
            (
                1, 2, "S1-T2",
                "Aerial GSD & Mission 2 Requirements Study",
                "تحليل مواصفات الكاميرا والـ GSD لارتفاع 50–100م",
                "توثيق أبعاد العلم (2م×1م) وحجمه المتوقع بالبيكسل على ارتفاع 50م و100م وزوايا التصوير العمودية لكاميرا Siyi A8 Mini.",
                30, "squad_systems", "Squad 2: Geo-ref & Systems", "Samy", "7",
            ),
            (
                1, 3, "S1-T3",
                "Dataset Strategy & Source Selection (Clean Start)",
                "اختيار مصادر واستراتيجية الداتاسيت من الصفر",
                "البحث والمقارنة لاختيار الداتاسيت المناسبة (صور جوية، داتاسيت متاحة، تصوير درون تجريبي، أو Synthetic) وتحديد خطة الجمع والـ Classes الأربعة.",
                40, "squad_ai", "Squad 1: AI & Detection", "Morshid", "10",
            ),
            (
                2, 1, "S2-T1",
                "Dataset Collection & Annotation (v1.0)",
                "تجميع الصور وعمل Annotation ومراجعة التوزيع",
                "تجميع الداتاسيت المختارة، توحيد صيغة الـ Labels، عمل Train/Val/Test Split سليم بدون Data Leakage، وإضافة Hard Negatives.",
                35, "squad_ai", "Squad 1: AI & Detection", "Morshid", "10",
            ),
            (
                2, 2, "S2-T2",
                "Realistic Augmentation Pipeline",
                "بناء بايبلاين الـ Augmentation الميداني",
                "تطبيق تأثيرات الدوران والـ Scale وسطوع شمس الصحراء والظلال والـ Motion Blur ومراجعة جودة الصور الناتجة.",
                25, "squad_ai", "Squad 1: AI & Detection", "Arwa", "8",
            ),
            (
                2, 3, "S2-T3",
                "Train & Evaluate Baseline YOLO Detector",
                "تدريب وتقييم أول موديل Baseline YOLO",
                "تدريب YOLOv8n / YOLOv11n ومقارنة النتائج عبر Confusion Matrix و mAP@0.5، مع رفع الأوزان وتوثيق التجربة.",
                40, "squad_ai", "Squad 1: AI & Detection", "Hend", "9",
            ),
            (
                3, 1, "S3-T1",
                "Small Object & Folded Flag Optimization",
                "تحسين كشف الأعلام الصغيرة والمطوية (50–100م)",
                "ضبط دقة الإدخال (1280px / Multi-scale) وتجربة Hard-Negative Mining وـ OBB/Rotation للوصول إلى mAP@0.5 >= 90%.",
                35, "squad_ai", "Squad 1: AI & Detection", "Arwa", "12",
            ),
            (
                3, 2, "S3-T2",
                "Siyi A8 Mini Camera Calibration",
                "معايرة كاميرا Siyi A8 Mini واستخراج الـ Intrinsics",
                "تصوير Checkerboard بالكاميرا الفعلية وحساب مصفوفة الكاميرا K ومعاملات التشوه وتحديث ملف camera_calibration.yaml.",
                25, "squad_systems", "Squad 2: Geo-ref & Systems", "Samy", "SYS-A",
            ),
            (
                3, 3, "S3-T3",
                "Geo-referencing Engine & RANSAC/Median Filter",
                "تطوير معادلات الـ Geo-referencing وفلاتر تنقية القراءات",
                "برمجة تحويل (u, v) إلى (Lat, Lon) مع Roll/Pitch/Yaw والـ Undistortion + تصفية القراءات المتتالية بـ RANSAC/Median لتحقيق خطأ < 5م في الاختبارات.",
                40, "squad_systems", "Squad 2: Geo-ref & Systems", "Samy", "SYS-A",
            ),
            (
                4, 1, "S4-T1",
                "Model Export & Raspberry Pi 5 Benchmark",
                "تصدير الموديل (ONNX/NCNN) واختبار السرعة على Pi 5",
                "تحويل الموديل الفائز وقياس زمن الفريم والحرارة واستهلاك المعالج على Raspberry Pi 5 للوصول إلى <= 40ms/frame.",
                35, "squad_ai", "Squad 1 + Squad 2 (مشترك)", "Abdelhamid", "SYS-B",
            ),
            (
                4, 2, "S4-T2",
                "Threaded RTSP Stream Ingestion (Siyi A8 Mini)",
                "تطوير كود سحب بث RTSP بدون تأخير (Bufferless)",
                "قراءة البث من الكاميرا عبر شبكة Ubiquiti في Thread منفصل مع Auto-reconnect للحفاظ على أحدث فريم لحظياً.",
                30, "squad_systems", "Squad 2: Geo-ref & Systems", "Abdelhamid", "SYS-B",
            ),
            (
                4, 3, "S4-T3",
                "MAVLink Telemetry Sync & Drop Servo Bridge",
                "مزامنة قراءات MAVLink وإرسال أوامر الهدف والإسقاط",
                "قراءة GLOBAL_POSITION_INT و ATTITUDE لحظياً ومزامنتها مع الفريم، وإرسال إحداثي العلم المستهدف وأمر السيرفو.",
                35, "squad_systems", "Squad 2: Geo-ref & Systems", "Abdelhamid", "SYS-B",
            ),
            (
                5, 1, "S5-T1",
                "Unified Mission 2 State Machine & Logging",
                "دمج المنظومة بالكامل في Mission 2 State Machine",
                "ربط الكشف + الـ Geo-ref + MAVLink في دورة Survey -> Target Lock -> Approach -> Drop -> RTL مع تسجيل كل الفريمات والإحداثيات.",
                40, "squad_ai", "Squad 1 + Squad 2 (مشترك)", "Osama", "SYS-C",
            ),
            (
                5, 2, "S5-T2",
                "Ground Vision GCS Overlay & Telemetry Viewer",
                "واجهة متابعة المحطة الأرضية (GCS Vision Viewer)",
                "عرض الفريم المباشر مع مربعات الكشف وإحداثيات الأعلام وحالة الجاهزية للإسقاط لفريق التحكم الأرضي.",
                25, "squad_systems", "Squad 2: Geo-ref & Systems", "Rewan", "SYS-C",
            ),
            (
                5, 3, "S5-T3",
                "ArduPilot SITL Simulation & 20-min Ground HIL",
                "اختبار محاكاة SITL واختبار أرضي متواصل 20 دقيقة",
                "تنفيذ مهمة كاملة في المحاكاة بدقة < 5م ثم تشغيل الهاردوير الكامل على الأرض 20 دقيقة بدون أي انقطاع والتكامل مع تيم Autonomous.",
                35, "squad_systems", "Squad 2: Geo-ref & Systems", "Rewan", "SYS-C",
            ),
            (
                6, 1, "S6-T1",
                "Field Flight Testing & GPS Ground-Truth Audit",
                "تجارب الطيران الميدانية وقياس الخطأ مقابل GPS حقيقي",
                "طيران على ارتفاع 50م و60م و80م فوق أعلام حقيقية ومقارنة الإحداثيات المحسوبة بـ Ground Truth لتحقيق خطأ < 15م.",
                40, "squad_systems", "Squad 1 + Squad 2 (مشترك)", "Rewan", "SYS-C",
            ),
            (
                6, 2, "S6-T2",
                "Precision Airdrop Timing & Wind Calibration",
                "ضبط توقيت ومعايرة إسقاط الشحنة (< 5 متر)",
                "ضبط تعويض سرعة الرياح وزمن فتح السيرفو من ارتفاع >= 50م لضمان هبوط الشحنة داخل دائرة 5 أمتار.",
                30, "squad_ai", "Squad 1 + Squad 2 (مشترك)", "Osama", "SYS-C",
            ),
            (
                6, 3, "S6-T3",
                "Final Engineering Docs, FRR Video & v1.0 Freeze",
                "التوثيق الهندسي (PDR/CDR)، فيديو الـ FRR، وتجميد الكود",
                "تسليم أجزاء الـ CV في التقارير الرسمية، ومونتاج فيديو التجارب الميدانية، وعمل Release v1.0 على GitHub.",
                30, "squad_systems", "Squad 1 + Squad 2 (مشترك)", "Hend", "SYS-C",
            ),
        ]

        for (
            stage_num,
            step_order,
            code,
            title,
            title_ar,
            desc_ar,
            weight_pct,
            squad_id,
            squad_label_ar,
            ind_owner_name,
            parallel_mod_code,
        ) in tasks_data:
            conn.execute(
                """
                INSERT INTO project_tasks (
                    stage_id, step_order, code, title, title_ar, description_ar,
                    weight_pct, status, progress_pct, squad_id, squad_label_ar,
                    individual_owner_id, parallel_module_id, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'todo', 0, ?, ?, ?, ?, ?)
                """,
                (
                    stage_ids[stage_num],
                    step_order,
                    code,
                    title,
                    title_ar,
                    desc_ar,
                    weight_pct,
                    squad_id,
                    squad_label_ar,
                    user_ids[ind_owner_name],
                    module_ids[parallel_mod_code],
                    now,
                ),
            )

        asmaa_id = user_ids["Eng. Asmaa Ibrahim"]
        conn.execute(
            """
            INSERT INTO announcements (author_id, title, body, priority, created_at)
            VALUES (?, ?, ?, 'important', ?)
            """,
            (
                asmaa_id,
                "انطلاق خطة الـ 3 شهور — تيم الـ Computer Vision (ORBIT UAV)",
                "أهلاً يا شباب! المنصة دي مخصصة لمتابعة تقدمكم في الـ Roadmap بالتوازي مع مراحل مشروع المسابقة. أي نقطة تخلصوها ارفعوا تحتها لينك الـ GitHub أو الشغل العملي عشان أراجعها معاكم أول بأول.",
                now,
            ),
        )

        for m_name in member_names:
            conn.execute(
                """
                INSERT INTO direct_messages (sender_id, recipient_id, body, is_read, created_at)
                VALUES (?, ?, ?, 0, ?)
                """,
                (
                    asmaa_id,
                    user_ids[m_name],
                    f"أهلاً يا {m_name}! أول ما تبدأ في الأسبوع الأول من الـ Roadmap أو تجهيز المرحلة الأولى، ابعتلي هنا لو وقف معاك أي جزء أو ارفع اللينك تحت التاسك للمراجعة.",
                    now,
                ),
            )

        conn.commit()
    finally:
        conn.close()
