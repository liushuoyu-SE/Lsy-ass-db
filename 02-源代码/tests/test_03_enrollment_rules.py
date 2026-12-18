"""T19~T30：选课与退选业务规则（真实调用 sp_enroll / sp_drop_course）。

覆盖：正常选课/退选、E102 休学、E103 教学班不存在、E104 同学期重复课程、
E105 先修未通过、E107 容量已满、E201 退选记录不存在、E202 已出分不可退选，
以及失败事务回滚后 enrolled_count 不发生漂移。
"""
from __future__ import annotations

from tests.conftest import auth, login


def _offering(client, admin_token, offering_id: int) -> dict:
    rows = client.get("/api/admin/offerings", params={"term": "2026春"}, headers=auth(admin_token)).json()["data"]
    return next(r for r in rows if r["offering_id"] == offering_id)


def test_enroll_and_drop_success_keeps_quota_consistent(client, admin_token, student_sun_token):
    before = _offering(client, admin_token, 6)
    assert before["enrolled_count"] == 2

    # 孙磊（20241104005，在读，已通过先修 CS1002）选 CS2001 教学班 6
    r = client.post("/api/student/enroll", json={"offering_id": 6}, headers=auth(student_sun_token))
    assert r.status_code == 200, r.text
    assert r.json()["message"] == "选课成功"
    after = _offering(client, admin_token, 6)
    assert after["enrolled_count"] == 3 and after["remaining"] == 57

    # 我的选课中能查到，且成绩为未出分
    mine = client.get("/api/student/enrollments", params={"term": "2026春"}, headers=auth(student_sun_token)).json()["data"]
    rec = next(x for x in mine if x["offering_id"] == 6)
    assert rec["grade"] is None and rec["grade_status"] == "正常"

    # 退选成功，名额释放
    d = client.post("/api/student/drop", json={"offering_id": 6}, headers=auth(student_sun_token))
    assert d.status_code == 200, d.text
    restored = _offering(client, admin_token, 6)
    assert restored["enrolled_count"] == 2 and restored["remaining"] == 58

    # 未选课再次退选：E201
    again = client.post("/api/student/drop", json={"offering_id": 6}, headers=auth(student_sun_token))
    assert again.status_code == 409 and again.json()["code"] == "E201"


def test_enroll_e104_duplicate_course_same_term(client, teacher1_token, student_lina_token, admin_token):
    # 李娜 2026春已选 CS1002 教学班 5，再选同课程其他教学班也应被 E104 拦截（若无其他教学班则选同一教学班）
    before = _offering(client, admin_token, 5)
    r = client.post("/api/student/enroll", json={"offering_id": 5}, headers=auth(student_lina_token))
    assert r.status_code == 409 and r.json()["code"] == "E104"
    after = _offering(client, admin_token, 5)
    assert after["enrolled_count"] == before["enrolled_count"] == 3


def test_enroll_e107_capacity_full(client, admin_token, student_chenchen_token):
    before = _offering(client, admin_token, 5)
    assert before["enrolled_count"] == before["capacity"] == 3
    r = client.post("/api/student/enroll", json={"offering_id": 5}, headers=auth(student_chenchen_token))
    assert r.status_code == 409 and r.json()["code"] == "E107"
    # 失败后已选人数不变，未发生超卖
    after = _offering(client, admin_token, 5)
    assert after["enrolled_count"] == 3
    # 学生端视图显示不可选、剩余 0
    offerings = client.get("/api/student/offerings", params={"term": "2026春"}, headers=auth(student_chenchen_token)).json()["data"]
    o5 = next(x for x in offerings if x["offering_id"] == 5)
    assert int(o5["selectable"]) == 0 and int(o5["remaining"]) == 0


def test_enroll_e105_prerequisite_not_passed(client, student_wangwu_token, admin_token):
    # 王五 CS1001 成绩 48 未通过，选 CS2002（先修 CS1001）触发 E105
    r = client.post("/api/student/enroll", json={"offering_id": 10}, headers=auth(student_wangwu_token))
    assert r.status_code == 409 and r.json()["code"] == "E105"
    after = _offering(client, admin_token, 10)
    assert after["enrolled_count"] == 0


def test_enroll_e102_suspended_student(client, client_login_helper=None):
    token = login(client, "20241104105")  # 何斌，学籍状态：休学
    r = client.post("/api/student/enroll", json={"offering_id": 6}, headers=auth(token))
    assert r.status_code == 409 and r.json()["code"] == "E102"


def test_enroll_e103_offering_not_found(client, student_sun_token):
    r = client.post("/api/student/enroll", json={"offering_id": 999999}, headers=auth(student_sun_token))
    assert r.status_code == 409 and r.json()["code"] == "E103"


def test_drop_e202_graded_course_locked(client, admin_token, student_wangwu_token):
    # 王五 2025秋 CS1001 教学班 1 成绩 48，已出分不可退选
    before = _offering(client, admin_token, 6)
    r = client.post("/api/student/drop", json={"offering_id": 1}, headers=auth(student_wangwu_token))
    assert r.status_code == 409 and r.json()["code"] == "E202"
    # 防止误删他人记录：郑强未选教学班 1，尝试退选该班记录 → E201（只能操作本人记录）
    zheng_token = login(client, "20241104103")
    r2 = client.post("/api/student/drop", json={"offering_id": 1}, headers=auth(zheng_token))
    assert r2.status_code == 409 and r2.json()["code"] == "E201"
    assert _offering(client, admin_token, 6)["enrolled_count"] == before["enrolled_count"]


def test_drop_e201_no_enrollment(client, student_sun_token):
    r = client.post("/api/student/drop", json={"offering_id": 10}, headers=auth(student_sun_token))
    assert r.status_code == 409 and r.json()["code"] == "E201"


def test_student_offerings_view_quota_fields(client, student_sun_token):
    rows = client.get("/api/student/offerings", params={"term": "2026春"}, headers=auth(student_sun_token)).json()["data"]
    assert len(rows) == 5
    for row in rows:
        assert {"offering_id", "course_id", "course_name", "credit", "teacher_name", "term",
                "classroom", "schedule", "capacity", "enrolled_count", "remaining", "selectable"} <= set(row.keys())
        assert int(row["remaining"]) == int(row["capacity"]) - int(row["enrolled_count"])
    # 关键字筛选
    filtered = client.get("/api/student/offerings", params={"term": "2026春", "keyword": "数据库"},
                          headers=auth(student_sun_token)).json()["data"]
    assert len(filtered) == 1 and filtered[0]["offering_id"] == 6