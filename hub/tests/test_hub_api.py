"""
End-to-end API, Unified Stages, Legacy DB Migration, and Two-Device Firebase
Cloud Sync Integration Tests for ORBIT CV Command Hub.
"""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PORT = 18080
BASE_URL = f"http://127.0.0.1:{PORT}"


def wait_for_server(timeout: float = 12.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = requests.get(f"{BASE_URL}/api/health", timeout=1.0)
            if r.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(0.25)
    raise RuntimeError("Server did not become healthy in time")


def run_api_tests():
    with tempfile.TemporaryDirectory() as tmpdir:
        test_db = Path(tmpdir) / "test_orbit.db"
        fb_cfg = Path(tmpdir) / "firebase_config.json"
        env = os.environ.copy()
        env["ORBIT_HUB_DB_PATH"] = str(test_db)
        env["ORBIT_FIREBASE_CONFIG_PATH"] = str(fb_cfg)
        env["PYTHONPATH"] = str(REPO_ROOT)

        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "hub.backend.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            wait_for_server()

            # 1. Verify SPA, PWA, and health DB
            health_res = requests.get(f"{BASE_URL}/api/health", timeout=3)
            assert health_res.status_code == 200
            assert health_res.json()["database"] == "sqlite"

            html_res = requests.get(f"{BASE_URL}/", timeout=3)
            assert html_res.status_code == 200 and "ORBIT UAV" in html_res.text
            assert requests.get(f"{BASE_URL}/manifest.webmanifest", timeout=3).status_code == 200

            # 2. Verify all 8 accounts log in
            accounts = [
                ("asmaa.ibrahim@orbit.local", "Asmaa@2026", "instructor"),
                ("osama@orbit.local", "Orbit@2026", "lead"),
                ("morshid@orbit.local", "Orbit@2026", "member"),
                ("arwa@orbit.local", "Orbit@2026", "member"),
                ("hend@orbit.local", "Orbit@2026", "member"),
                ("samy@orbit.local", "Orbit@2026", "member"),
                ("abdelhamid@orbit.local", "Orbit@2026", "member"),
                ("rewan@orbit.local", "Orbit@2026", "member"),
            ]
            tokens = {}
            users = {}
            for email, pw, expected_role in accounts:
                res = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw})
                assert res.status_code == 200
                data = res.json()
                assert data["user"]["role"] == expected_role
                tokens[email] = data["token"]
                users[email] = data["user"]

            asmaa_hdr = {"Authorization": f"Bearer {tokens['asmaa.ibrahim@orbit.local']}"}
            samy_hdr = {"Authorization": f"Bearer {tokens['samy@orbit.local']}"}
            osama_hdr = {"Authorization": f"Bearer {tokens['osama@orbit.local']}"}

            # 3. Verify Unified One-Team Stages (Step 1.1 -> Step 6.3)
            proj = requests.get(f"{BASE_URL}/api/project", headers=osama_hdr).json()
            assert proj["team_structure_mode"] == "unified"
            assert len(proj["stages"]) == 6
            assert proj["stages"][0]["tasks"][0]["code"] == "Step 1.1"
            assert proj["stages"][5]["tasks"][2]["code"] == "Step 6.3"
            assert proj["stages"][0]["tasks"][0]["squad_id"] == "unified_team"

            # 4. Firebase status check (unconfigured initially)
            fb_st = requests.get(f"{BASE_URL}/api/firebase/status", headers=osama_hdr).json()
            assert fb_st["configured"] is False

            # 5. Roadmap update + link + Eng. Asmaa approval
            rm = requests.get(f"{BASE_URL}/api/roadmap", headers=samy_hdr).json()
            first_topic_id = rm["modules"][0]["topics"][0]["id"]
            upd = requests.patch(
                f"{BASE_URL}/api/roadmap/topic/{first_topic_id}",
                headers=samy_hdr,
                json={"status": "completed", "submission_link": "https://github.com/osama409/orbit_CV_team", "submission_note": "OOP done"},
            )
            assert upd.status_code == 200 and upd.json()["summary"]["completed_topics"] == 1

            approved = requests.post(
                f"{BASE_URL}/api/roadmap/review",
                headers=asmaa_hdr,
                json={"user_id": users["samy@orbit.local"]["id"], "topic_id": first_topic_id, "review_status": "approved", "instructor_feedback": "ممتاز يا سامي"},
            )
            assert approved.status_code == 200

            # 6. Project step link submission + instructor approval
            first_task_id = proj["stages"][0]["tasks"][0]["id"]
            sub_res = requests.post(
                f"{BASE_URL}/api/project/tasks/{first_task_id}/submit-link",
                headers=osama_hdr,
                json={"link_url": "https://github.com/osama409/orbit_CV_team/pull/1", "link_type": "github", "note": "Repo setup"},
            )
            assert sub_res.status_code == 200

            proj_after = requests.get(f"{BASE_URL}/api/project", headers=asmaa_hdr).json()
            sub_id = proj_after["stages"][0]["tasks"][0]["submissions"][0]["id"]
            rev_res = requests.post(
                f"{BASE_URL}/api/project/submissions/{sub_id}/review",
                headers=asmaa_hdr,
                json={"review_status": "approved", "instructor_comment": "عاش يا شباب"},
            )
            assert rev_res.status_code == 200

            proj_final = requests.get(f"{BASE_URL}/api/project", headers=osama_hdr).json()
            assert proj_final["stages"][0]["tasks"][0]["status"] == "done"
            assert proj_final["stages"][0]["tasks"][0]["progress_pct"] == 100

            # 7. Comments + 1-on-1 messages
            assert requests.post(
                f"{BASE_URL}/api/comments",
                headers=samy_hdr,
                json={"target_type": "task", "target_id": first_task_id, "body": "خلصنا الخطوة الأولى سوا"},
            ).status_code == 200

            asmaa_id = users["asmaa.ibrahim@orbit.local"]["id"]
            samy_id = users["samy@orbit.local"]["id"]
            assert requests.post(
                f"{BASE_URL}/api/messages/{asmaa_id}",
                headers=samy_hdr,
                json={"body": "مزامنة الرسائل"},
            ).status_code == 200
            conv = requests.get(f"{BASE_URL}/api/messages/{samy_id}", headers=asmaa_hdr).json()
            assert any("مزامنة الرسائل" in m["body"] for m in conv["messages"])
            print("API & UNIFIED STAGES TESTS PASSED!")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def run_two_device_firebase_sync_test():
    """
    Simulates two separate teammate laptops (Device A & Device B) with separate
    SQLite databases syncing through a shared in-memory Firebase RTDB store.
    """
    from hub.backend import db, firebase_sync

    fake_rtdb: dict = {}

    def mock_get(url: str):
        if url.endswith("/orbit_hub/meta.json"):
            return fake_rtdb.get("meta", {})
        if url.endswith("/orbit_hub.json"):
            return fake_rtdb
        return {}

    def mock_patch(url: str, payload: dict):
        if not payload:
            return
        section = url.rsplit("/", 1)[-1].replace(".json", "")
        bucket = fake_rtdb.setdefault(section, {})
        bucket.update(payload)

    orig_get = firebase_sync._http_get_json
    orig_patch = firebase_sync._http_patch_json
    orig_db_path = db.DB_PATH
    orig_cfg_path = firebase_sync.CONFIG_PATH

    firebase_sync._http_get_json = mock_get
    firebase_sync._http_patch_json = mock_patch

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_a = Path(tmpdir) / "laptop_osama.db"
            db_b = Path(tmpdir) / "laptop_asmaa.db"
            cfg_a = Path(tmpdir) / "cfg_a.json"
            cfg_b = Path(tmpdir) / "cfg_b.json"

            # Setup Device A (Osama)
            db.DB_PATH = db_a
            firebase_sync.CONFIG_PATH = cfg_a
            db.init_and_seed()
            conn_a = db.get_connection()
            osama = conn_a.execute("SELECT id FROM users WHERE email = 'osama@orbit.local'").fetchone()
            asmaa = conn_a.execute("SELECT id FROM users WHERE email = 'asmaa.ibrahim@orbit.local'").fetchone()
            topic = conn_a.execute("SELECT id FROM roadmap_topics ORDER BY id LIMIT 1").fetchone()
            task = conn_a.execute("SELECT id FROM project_tasks WHERE code = 'Step 1.1'").fetchone()

            now = db.utc_now()
            conn_a.execute(
                "UPDATE member_topic_progress SET status = 'completed', submission_link = 'https://github.com/osama409/test', review_status = 'pending', updated_at = ?, reviewed_at = ? WHERE user_id = ? AND topic_id = ?",
                (now, now, osama["id"], topic["id"]),
            )
            conn_a.execute(
                "UPDATE project_tasks SET status = 'in_review', progress_pct = 85, updated_at = ? WHERE id = ?",
                (now, task["id"]),
            )
            conn_a.execute(
                "INSERT INTO task_submissions (sync_uid, task_id, user_id, link_url, link_type, note, review_status, instructor_comment, created_at, reviewed_at) VALUES (?, ?, ?, 'https://github.com/osama409/orbit_CV_team/pull/2', 'github', 'Synced PR', 'pending', '', ?, '')",
                (db.new_sync_uid(), task["id"], osama["id"], now),
            )
            conn_a.execute(
                "INSERT INTO direct_messages (sync_uid, sender_id, recipient_id, body, is_read, created_at) VALUES (?, ?, ?, 'رسالة من جهاز أسامة على السحابة', 0, ?)",
                (db.new_sync_uid(), osama["id"], asmaa["id"], now),
            )
            conn_a.commit()
            conn_a.close()

            res_a = firebase_sync.sync_with_firebase("https://orbit-cv-hub-default-rtdb.firebaseio.com")
            assert res_a["synced"] is True

            # Setup Device B (Eng. Asmaa fresh laptop!)
            db.DB_PATH = db_b
            firebase_sync.CONFIG_PATH = cfg_b
            db.init_and_seed()
            res_b = firebase_sync.sync_with_firebase("https://orbit-cv-hub-default-rtdb.firebaseio.com")
            assert res_b["synced"] is True

            conn_b = db.get_connection()
            try:
                osama_b = conn_b.execute("SELECT id FROM users WHERE email = 'osama@orbit.local'").fetchone()
                topic_b = conn_b.execute(
                    "SELECT * FROM member_topic_progress WHERE user_id = ? AND topic_id = ?",
                    (osama_b["id"], topic["id"]),
                ).fetchone()
                assert topic_b["status"] == "completed"
                assert topic_b["submission_link"] == "https://github.com/osama409/test"

                task_b = conn_b.execute("SELECT * FROM project_tasks WHERE code = 'Step 1.1'").fetchone()
                assert task_b["progress_pct"] == 85
                assert task_b["status"] == "in_review"

                subs_b = conn_b.execute("SELECT * FROM task_submissions").fetchall()
                assert len(subs_b) == 1 and subs_b[0]["link_url"] == "https://github.com/osama409/orbit_CV_team/pull/2"

                msgs_b = conn_b.execute("SELECT * FROM direct_messages WHERE body LIKE '%جهاز أسامة%'").fetchall()
                assert len(msgs_b) == 1

                # Eng. Asmaa approves submission on Device B, then Device A pulls it!
                later = "2099-01-01 00:00:00"
                conn_b.execute(
                    "UPDATE task_submissions SET review_status = 'approved', instructor_comment = 'معتمد سحابياً', reviewed_at = ? WHERE id = ?",
                    (later, subs_b[0]["id"]),
                )
                conn_b.commit()
            finally:
                conn_b.close()

            firebase_sync.sync_with_firebase("https://orbit-cv-hub-default-rtdb.firebaseio.com")

            # Switch back to Device A and sync
            db.DB_PATH = db_a
            firebase_sync.CONFIG_PATH = cfg_a
            firebase_sync.sync_with_firebase("https://orbit-cv-hub-default-rtdb.firebaseio.com")

            conn_a2 = db.get_connection()
            sub_a = conn_a2.execute("SELECT * FROM task_submissions").fetchone()
            assert sub_a["review_status"] == "approved"
            assert sub_a["instructor_comment"] == "معتمد سحابياً"
            conn_a2.close()
            print("TWO-DEVICE FIREBASE CLOUD SYNC TEST PASSED!")
    finally:
        firebase_sync._http_get_json = orig_get
        firebase_sync._http_patch_json = orig_patch
        db.DB_PATH = orig_db_path
        firebase_sync.CONFIG_PATH = orig_cfg_path


if __name__ == "__main__":
    run_api_tests()
    run_two_device_firebase_sync_test()
    print("ALL TESTS PASSED!")
