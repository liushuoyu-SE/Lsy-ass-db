"""T34~T48：教师成绩录入（sp_input_grade）、成绩单、班级汇总、排名、学业预警与 CSV 导出。"""
from __future__ import annotations

from tests.conftest import auth


def test_teacher_offerings_and_roster(client, teacher1_token, teacher2_token):
    t1 = client.get("/api/teacher/offerings", headers=auth(teacher1_token)).json()["data"]
    assert len(t1) == 4
    assert {r["offering_id"] for r in t1} == {2, 4, 6, 7}
    t2 = client.get("/api/teacher/offerings", headers=auth(teacher2_token)).json()["data"]
    assert {r["offering_id"] for r in t2} == {1, 10}

    roster = client.get("/api/teacher/offerings/6/roster", headers=auth(teacher1_token)).json()["data"]
    assert roster["offering"]["course_name"] == "数据库原理"
    assert len(roster["roster"]) == 2
    assert {s["student_id"] for s in roster["roster"]} == {"20241104001", "20241104004"}
    assert all(s["grade"] is None and s["grade_status"] == "正常" for s in roster["roster"])


def test_grade_validation_errors(client, teacher1_token, teacher2_token):
    h = auth(teacher2_token)
    base = {"offering_id": 1, "student_id": "20241104001", "status": "正常"}

    r = client.post("/api/teacher/grades", headers=h, json={**base, "grade": 120})
    assert r.status_code == 409 and r.json()["code"] == "E301"
    r = client.post("/api/teacher/grades", headers=h, json={**base, "grade": -0.1})
    assert r.status_code == 409 and r.json()["code"] == "E301"
    r = client.post("/api/teacher/grades", headers=h, json={**base, "grade": None})
    assert r.status_code == 409 and r.json()["code"] == "E301"
    # 非法状态被应用层 Schema 拦截（422），数据库存储过程内部同样有 E303 兜底
    r = client.post("/api/teacher/grades", headers=h, json={**base, "grade": 80, "status": "作弊"})
    assert r.status_code == 422 and r.json()["code"] == "E_PARAM"

    # E302：选课记录不存在（陈晨未选教学班 6，由 T0000001 任教）
    r = client.post("/api/teacher/grades", headers=auth(teacher1_token), json={
        "offering_id": 6, "student_id": "20241104501", "grade": 85, "status": "正常"})
    assert r.status_code == 409 and r.json()["code"] == "E302"

    # 错误请求不得改变原成绩（张伟 92.0 仍为 92.0）
    rows = client.get("/api/reports/transcripts", params={"student_id": "20241104001", "term": "2025秋"},
                      headers=auth(teacher2_token)).json()["data"]
    row = next(r for r in rows if r["course_id"] == "CS1001")
    assert float(row["grade"]) == 92.0 and row["grade_status"] == "正常"


def test_grade_input_flow_and_restore(client, teacher2_token):
    """修改成绩→重复保存幂等→缺考→缓考→恢复原成绩，全程校验视图联动。"""
    h = auth(teacher2_token)
    payload = {"offering_id": 1, "student_id": "20241104001", "status": "正常"}
    try:
        r = client.post("/api/teacher/grades", headers=h, json={**payload, "grade": 93.5})
        assert r.status_code == 200, r.text
        rec = r.json()["data"]["record"]
        assert float(rec["grade"]) == 93.5 and rec["grade_status"] == "正常"

        # 重复录入相同成绩：不误报 ROW_COUNT=0（甲修正版关键修复点）
        r = client.post("/api/teacher/grades", headers=h, json={**payload, "grade": 93.5})
        assert r.status_code == 200, r.text
        assert float(r.json()["data"]["record"]["grade"]) == 93.5

        # 成绩单视图同步更新
        rows = client.get("/api/reports/transcripts", params={"student_id": "20241104001", "term": "2025秋"},
                          headers=h).json()["data"]
        row = next(x for x in rows if x["course_id"] == "CS1001")
        assert float(row["grade"]) == 93.5 and float(row["gpa"]) == 4.0

        # 缺考：成绩强制记 0 分，计入不及格但不触发预警（仅 4 学分 < 12）
        r = client.post("/api/teacher/grades", headers=h, json={**payload, "status": "缺考"})
        assert r.status_code == 200, r.text
        assert float(r.json()["data"]["record"]["grade"]) == 0.0
        assert r.json()["data"]["record"]["grade_status"] == "缺考"
        warnings = client.get("/api/reports/warnings", headers=h).json()["data"]
        assert all(w["student_id"] != "20241104001" for w in warnings)

        # 缓考：成绩置 NULL（未出分），不计入不及格
        r = client.post("/api/teacher/grades", headers=h, json={**payload, "status": "缓考"})
        assert r.status_code == 200, r.text
        assert r.json()["data"]["record"]["grade"] is None
        assert r.json()["data"]["record"]["grade_status"] == "缓考"
        rows = client.get("/api/reports/transcripts", params={"student_id": "20241104001", "term": "2025秋"},
                          headers=h).json()["data"]
        row = next(x for x in rows if x["course_id"] == "CS1001")
        assert row["grade"] is None and row["grade_status"] == "缓考"
        # 缓考课程不出现在排名视图中
        ranking = client.get("/api/reports/ranking", params={"offering_id": 1}, headers=h).json()["data"]
        assert all(x["student_id"] != "20241104001" for x in ranking)
    finally:
        # 恢复初始数据：张伟 CS1001 成绩 92.0 正常
        restore = client.post("/api/teacher/grades", headers=h, json={**payload, "grade": 92.0})
        assert restore.status_code == 200, restore.text
    rows = client.get("/api/reports/transcripts", params={"student_id": "20241104001", "term": "2025秋"},
                      headers=h).json()["data"]
    row = next(x for x in rows if x["course_id"] == "CS1001")
    assert float(row["grade"]) == 92.0 and row["grade_status"] == "正常"


def test_class_summary_view_filters(client, teacher2_token, admin_token):
    h = auth(teacher2_token)
    rows = client.get("/api/reports/class-summary", params={"term": "2025秋", "course_id": "CS1001"},
                      headers=h).json()["data"]
    row = next(r for r in rows if r["class_name"] == "软件工程2401班")
    assert row["course_name"] == "高级语言程序设计"
    assert row["graded_count"] == 5
    assert float(row["avg_score"]) == 72.4
    assert float(row["max_score"]) == 92.0
    assert float(row["min_score"]) == 48.0
    assert float(row["pass_rate"]) == 80.0

    # 按班级过滤
    class_rows = client.get("/api/reports/class-summary", params={"term": "2025秋", "class_id": 1},
                            headers=h).json()["data"]
    assert class_rows and all(r["class_id"] == 1 for r in class_rows)
    # 2026春 演示数据中尚无已出分课程
    empty = client.get("/api/reports/class-summary", params={"term": "2026春"}, headers=h).json()["data"]
    assert empty == []
    # 管理员同样可以查看
    assert client.get("/api/reports/class-summary", headers=auth(admin_token)).status_code == 200


def test_ranking_view_and_student_own_ranking(client, teacher2_token, student_sun_token):
    h = auth(teacher2_token)
    rows = client.get("/api/reports/ranking", params={"offering_id": 1}, headers=h).json()["data"]
    assert len(rows) == 9
    assert rows[0]["student_name"] == "张伟" and float(rows[0]["grade"]) == 92.0 and rows[0]["rank_no"] == 1
    assert rows[-1]["student_name"] == "王五" and float(rows[-1]["grade"]) == 48.0 and rows[-1]["rank_no"] == 9
    assert [r["rank_no"] for r in rows] == list(range(1, 10))
    # 课程编号过滤（视图无课程编号列，通过子查询映射课程名称）
    cs1002 = client.get("/api/reports/ranking", params={"term": "2025秋", "course_id": "CS1002"},
                        headers=h).json()["data"]
    assert len(cs1002) == 3 and {r["student_id"] for r in cs1002} == {
        "20241104001", "20241104004", "20241104005"}

    # 学生只能看到自己的排名
    own = client.get("/api/student/ranking", headers=auth(student_sun_token)).json()["data"]
    assert own and all(r["student_id"] == "20241104005" for r in own)
    assert {r["course_name"] for r in own} == {"高级语言程序设计", "数据结构"}
    # 教师/管理员可按学号筛选排名：张伟已出分 3 门课程（2025秋 CS1001/CS1002/MA1001）
    by_student = client.get("/api/reports/ranking", params={"student_id": "20241104001"},
                            headers=h).json()["data"]
    assert len(by_student) == 3
    assert all(r["student_id"] == "20241104001" for r in by_student)


def test_academic_warning_view(client, teacher2_token, student_wangwu_token, student_sun_token):
    h = auth(teacher2_token)
    warnings = client.get("/api/reports/warnings", headers=h).json()["data"]
    assert len(warnings) == 1
    w = warnings[0]
    assert w["student_id"] == "20241104003" and w["student_name"] == "王五"
    assert w["failed_courses"] == 4 and float(w["failed_credits"]) == 14.0
    assert float(w["weighted_gpa"]) == 0.0

    mine = client.get("/api/student/warning", headers=auth(student_wangwu_token)).json()["data"]
    assert mine["warning"] is True
    assert mine["record"]["student_id"] == "20241104003"
    assert float(mine["record"]["failed_credits"]) == 14.0

    safe = client.get("/api/student/warning", headers=auth(student_sun_token)).json()["data"]
    assert safe["warning"] is False and safe["record"] is None


def test_csv_exports(client, teacher2_token, student_sun_token):
    # 学生导出个人成绩单（全部学期）
    r = client.get("/api/student/transcript/export", headers=auth(student_sun_token))
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    assert r.content.startswith(b"\xef\xbb\xbf")
    text = r.content.decode("utf-8-sig")
    assert text.splitlines()[0] == "学号,姓名,班级,学期,课程编号,课程名称,学分,课程性质,任课教师,成绩,成绩状态,绩点"
    assert "孙磊" in text and "CS1001" in text and "CS1002" in text and "GE1001" in text
    # 按学期筛选导出
    r = client.get("/api/student/transcript/export", params={"term": "2026春"}, headers=auth(student_sun_token))
    text = r.content.decode("utf-8-sig")
    assert "GE1001" in text and "CS1001" not in text

    # 教师导出班级成绩汇总
    r = client.get("/api/reports/class-summary/export", params={"term": "2025秋", "course_id": "CS1001"},
                   headers=auth(teacher2_token))
    assert r.status_code == 200
    text = r.content.decode("utf-8-sig")
    assert text.splitlines()[0].startswith("班级编号,班级,学期,课程编号,课程名称")
    assert "软件工程2401班" in text and "高级语言程序设计" in text

    # 教师导出学业预警名单
    r = client.get("/api/reports/warnings/export", headers=auth(teacher2_token))
    assert r.status_code == 200
    text = r.content.decode("utf-8-sig")
    assert "学号,姓名,班级,不及格门数,不及格学分,加权平均绩点" in text and "王五" in text

    # 学生无权导出班级汇总
    assert client.get("/api/reports/class-summary/export", headers=auth(student_sun_token)).status_code == 403


def test_meta_endpoint(client, student_sun_token):
    meta = client.get("/api/meta", headers=auth(student_sun_token)).json()["data"]
    assert meta["current_term"] == "2026春"
    assert "2025秋" in meta["terms"] and "2026春" in meta["terms"]
    assert len(meta["classes"]) == 3 and len(meta["courses"]) == 8
    assert meta["course_types"] == ["必修", "选修"]
    assert meta["student_statuses"] == ["在读", "休学", "退学", "毕业"]