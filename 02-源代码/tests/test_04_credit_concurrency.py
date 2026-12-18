"""T31~T33：学分上限 E106 与并发选课容量控制（创建临时数据并在结束时清理）。"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from backend.main import app
from tests.conftest import auth, login

ADMIN_PWD = "Demo@1234"


def _cleanup(client, admin_token, course_ids, offering_ids, student_ids, student_token=None):
    h = auth(admin_token)
    if student_token:
        for oid in offering_ids:
            client.post("/api/student/drop", json={"offering_id": oid}, headers=auth(student_token))
    for oid in offering_ids:
        client.delete(f"/api/admin/offerings/{oid}", headers=h)
    for cid in course_ids:
        client.delete(f"/api/admin/courses/{cid}", headers=h)
    for sid in student_ids:
        client.delete(f"/api/admin/students/{sid}", headers=h)


def test_credit_limit_e106_with_temp_courses(client, admin_token):
    h = auth(admin_token)
    course_ids = ["ZZ9201", "ZZ9202", "ZZ9203"]
    offering_ids = []
    student_id = "20249999002"
    token = None
    try:
        for idx, (cid, name) in enumerate(zip(course_ids, ["学分测试一", "学分测试二", "学分测试三"]), start=1):
            r = client.post("/api/admin/courses", headers=h, json={
                "course_id": cid, "course_name": name, "credit": 10, "course_type": "选修", "hours": 10})
            assert r.status_code == 200, r.text
            o = client.post("/api/admin/offerings", headers=h, json={
                "course_id": cid, "teacher_id": "T0000001", "term": "2026秋", "capacity": 10,
                "classroom": "机房A", "schedule": "周六1-2节"})
            assert o.status_code == 200, o.text
            offering_ids.append(o.json()["data"]["offering_id"])
        s = client.post("/api/admin/students", headers=h, json={
            "student_id": student_id, "s_name": "学分上限测试", "gender": "男", "class_id": 3, "s_status": "在读"})
        assert s.status_code == 200, s.text
        token = login(client, student_id, ADMIN_PWD)

        # 第 1 门 10 学分成功，第 2 门累计 20 学分成功，第 3 门累计 30 > 25 触发 E106
        r1 = client.post("/api/student/enroll", json={"offering_id": offering_ids[0]}, headers=auth(token))
        assert r1.status_code == 200, r1.text
        r2 = client.post("/api/student/enroll", json={"offering_id": offering_ids[1]}, headers=auth(token))
        assert r2.status_code == 200, r2.text
        r3 = client.post("/api/student/enroll", json={"offering_id": offering_ids[2]}, headers=auth(token))
        assert r3.status_code == 409, r3.text
        assert r3.json()["code"] == "E106"

        # 第三次失败后该教学班人数保持 0（事务回滚）
        rows = client.get("/api/admin/offerings", params={"term": "2026秋"}, headers=h).json()["data"]
        third = next(x for x in rows if x["offering_id"] == offering_ids[2])
        assert third["enrolled_count"] == 0
    finally:
        _cleanup(client, admin_token, course_ids, offering_ids, [student_id], token)


def test_concurrent_capacity_only_one_wins(client, admin_token):
    """两个学生并发抢容量为 1 的教学班：锁教学班行，只能有 1 人成功，另一人得到 E107。"""
    h = auth(admin_token)
    course_id = "ZZ9204"
    offering_id = None
    students = ["20249999003", "20249999004"]
    tokens = {}
    try:
        r = client.post("/api/admin/courses", headers=h, json={
            "course_id": course_id, "course_name": "并发容量测试", "credit": 1, "course_type": "选修", "hours": 8})
        assert r.status_code == 200, r.text
        o = client.post("/api/admin/offerings", headers=h, json={
            "course_id": course_id, "teacher_id": "T0000001", "term": "2026秋", "capacity": 1,
            "classroom": "机房B", "schedule": "周日1-2节"})
        assert o.status_code == 200, o.text
        offering_id = o.json()["data"]["offering_id"]
        for sid, name in zip(students, ["并发甲", "并发乙"]):
            s = client.post("/api/admin/students", headers=h, json={
                "student_id": sid, "s_name": name, "gender": "男", "class_id": 3, "s_status": "在读"})
            assert s.status_code == 200, s.text

        # 先在主线程登录，避免把登录耗时带入并发窗口；每个线程使用独立 TestClient
        for sid in students:
            tokens[sid] = login(client, sid, ADMIN_PWD)

        barrier = threading.Barrier(2)

        def worker(sid: str):
            with TestClient(app) as own_client:
                barrier.wait(timeout=10)
                resp = own_client.post("/api/student/enroll", json={"offering_id": offering_id},
                                       headers=auth(tokens[sid]))
                return sid, resp.status_code, resp.json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, students))

        statuses = sorted(code for _, code, _ in results)
        assert statuses == [200, 409], results
        loser = next((sid, body) for sid, code, body in results if code == 409)
        assert loser[1]["code"] == "E107"

        rows = client.get("/api/admin/offerings", params={"term": "2026秋"}, headers=h).json()["data"]
        target = next(x for x in rows if x["offering_id"] == offering_id)
        assert target["enrolled_count"] == 1, "并发选课不能超卖"
    finally:
        if offering_id is not None:
            # 让成功者退选，确保随后能删除教学班/学生
            for sid in students:
                if sid in tokens:
                    client.post("/api/student/drop", json={"offering_id": offering_id}, headers=auth(tokens[sid]))
            client.delete(f"/api/admin/offerings/{offering_id}", headers=h)
        client.delete(f"/api/admin/courses/{course_id}", headers=h)
        for sid in students:
            client.delete(f"/api/admin/students/{sid}", headers=h)


def test_overview_still_clean_after_temp_tests(client, admin_token):
    counts = client.get("/api/admin/overview", headers=auth(admin_token)).json()["data"]["counts"]
    assert counts["student_count"] == 12
    assert counts["course_count"] == 8
    assert counts["offering_count"] == 10
    assert counts["enrollment_count"] == 29