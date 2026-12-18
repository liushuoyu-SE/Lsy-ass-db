"""T01~T08：健康检查、登录认证、令牌校验与角色权限隔离。"""
from __future__ import annotations

from tests.conftest import auth, login


def test_health_and_database(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["status"] == "up"
    assert data["database"]["db_name"] == "student_course_db"
    assert data["database"]["version"].startswith("8.")


def test_login_success_for_three_roles(client):
    for account, role in [("admin", "admin"), ("T0000002", "teacher"), ("20241104005", "student")]:
        resp = client.post("/api/auth/login", json={"account": account, "password": "Demo@1234"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert body["data"]["user"]["role"] == role
        assert body["data"]["token"]
        me = client.get("/api/auth/me", headers=auth(body["data"]["token"]))
        assert me.status_code == 200
        assert me.json()["data"]["role"] == role


def test_login_wrong_password_or_account(client):
    r1 = client.post("/api/auth/login", json={"account": "admin", "password": "wrong-password"})
    assert r1.status_code == 401
    assert r1.json()["code"] == "E401"

    r2 = client.post("/api/auth/login", json={"account": "not-exist-account", "password": "Demo@1234"})
    assert r2.status_code == 401
    assert r2.json()["code"] == "E401"

    # 口令错误与账号不存在提示一致，避免账号枚举
    assert r1.json()["message"] == r2.json()["message"]


def test_login_sql_injection_is_parameterized(client):
    resp = client.post("/api/auth/login", json={"account": "admin' OR '1'='1", "password": "x"})
    assert resp.status_code == 401
    # 通过管理员接口做关键字查询，注入字符串仅作为普通 LIKE 参数
    token = login(client, "admin")
    resp = client.get("/api/admin/students", params={"keyword": "' OR 1=1 --"}, headers=auth(token))
    assert resp.status_code == 200
    assert resp.json()["data"] == []
    # 密码参数长度校验
    resp = client.post("/api/auth/login", json={"account": "", "password": "x"})
    assert resp.status_code == 422
    assert resp.json()["code"] == "E_PARAM"


def test_missing_or_invalid_token_returns_401(client):
    assert client.get("/api/admin/classes").status_code == 401
    r = client.get("/api/student/transcript", headers={"Authorization": "Bearer invalid.token"})
    assert r.status_code == 401
    assert r.json()["code"] == "E401"
    # 被篡改签名的令牌
    token = login(client, "admin")
    tampered = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
    assert client.get("/api/auth/me", headers=auth(tampered)).status_code == 401


def test_role_permissions_isolation(client, admin_token, teacher1_token, student_sun_token,
                                    student_lina_token, teacher2_token):
    # 未授权角色访问管理员接口
    assert client.get("/api/admin/classes", headers=auth(student_sun_token)).status_code == 403
    assert client.get("/api/admin/classes", headers=auth(teacher1_token)).status_code == 403
    # 学生不能访问教师成绩录入接口 / 教师不能替学生选课 / 管理员不能调用学生选课接口
    assert client.get("/api/teacher/offerings", headers=auth(student_sun_token)).status_code == 403
    assert client.post("/api/student/enroll", json={"offering_id": 6}, headers=auth(teacher1_token)).status_code == 403
    assert client.post("/api/student/enroll", json={"offering_id": 6}, headers=auth(admin_token)).status_code == 403
    # 学生不能查看班级汇总与预警名单
    assert client.get("/api/reports/class-summary", headers=auth(student_sun_token)).status_code == 403
    assert client.get("/api/reports/warnings", headers=auth(student_sun_token)).status_code == 403
    assert client.get("/api/reports/warnings/export", headers=auth(student_sun_token)).status_code == 403
    # 教师不能修改基础数据
    assert client.post("/api/admin/classes", json={"class_name": "X", "major": "Y", "grade": 2024},
                       headers=auth(teacher1_token)).status_code == 403
    # 教师越权查看/录入他人教学班成绩（T0000002 不任教 offering 6）
    assert client.get("/api/teacher/offerings/6/roster", headers=auth(teacher2_token)).status_code == 403
    r = client.post("/api/teacher/grades", json={"offering_id": 6, "student_id": "20241104001",
                                                 "grade": 80, "status": "正常"}, headers=auth(teacher2_token))
    assert r.status_code == 403 and r.json()["code"] == "E403"


def test_student_cannot_read_others_transcript(client, student_lina_token):
    # 学生访问通用成绩单接口时，即使传入其他学号也只能得到本人数据
    resp = client.get("/api/reports/transcripts", params={"student_id": "20241104001"},
                      headers=auth(student_lina_token))
    assert resp.status_code == 200
    rows = resp.json()["data"]
    assert rows, "李娜应有成绩单记录"
    assert all(row["student_id"] == "20241104002" for row in rows)
    # 学生个人成绩单/排名接口同样只返回本人数据
    mine = client.get("/api/student/transcript", headers=auth(student_lina_token)).json()["data"]
    assert mine and all(row["student_id"] == "20241104002" for row in mine)
    rank = client.get("/api/student/ranking", headers=auth(student_lina_token)).json()["data"]
    assert all(row["student_id"] == "20241104002" for row in rank)