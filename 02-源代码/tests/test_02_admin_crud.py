"""T09~T18：管理员基础数据维护（班级/学生/教师/课程/先修关系/教学班）与多条件查询。"""
from __future__ import annotations

from tests.conftest import auth


def test_class_crud_and_multi_query(client, admin_token):
    h = auth(admin_token)
    all_rows = client.get("/api/admin/classes", headers=h).json()["data"]
    assert len(all_rows) == 3
    # 多条件查询：关键字、专业、年级
    assert len(client.get("/api/admin/classes", params={"keyword": "软件"}, headers=h).json()["data"]) == 2
    assert len(client.get("/api/admin/classes", params={"major": "数据科学"}, headers=h).json()["data"]) == 1
    assert len(client.get("/api/admin/classes", params={"grade": 2024}, headers=h).json()["data"]) == 3

    create = client.post("/api/admin/classes", headers=h, json={
        "class_name": "测试班级-验收", "major": "测试专业", "grade": 2026, "advisor": "测试班主任"})
    assert create.status_code == 200, create.text
    class_id = create.json()["data"]["class_id"]
    # 唯一约束 + 服务层友好提示
    dup = client.post("/api/admin/classes", headers=h, json={
        "class_name": "测试班级-验收", "major": "测试专业", "grade": 2026})
    assert dup.status_code == 400 and dup.json()["code"] == "E_CLASS_DUPLICATE"
    # 非法年级被 Pydantic 拦截
    bad = client.post("/api/admin/classes", headers=h, json={
        "class_name": "非法年级班", "major": "测试", "grade": 1999})
    assert bad.status_code == 422 and bad.json()["code"] == "E_PARAM"

    update = client.put(f"/api/admin/classes/{class_id}", headers=h, json={
        "class_name": "测试班级-验收（已修改）", "major": "测试专业", "grade": 2027, "advisor": "新班主任"})
    assert update.status_code == 200 and update.json()["data"]["grade"] == 2027

    # 有学生的班级受外键 RESTRICT 保护
    ref = client.delete("/api/admin/classes/1", headers=h)
    assert ref.status_code == 409 and ref.json()["code"] == "E_DB_REFERENCED"

    delete = client.delete(f"/api/admin/classes/{class_id}", headers=h)
    assert delete.status_code == 200
    assert client.delete(f"/api/admin/classes/{class_id}", headers=h).status_code == 404


def test_student_crud_multi_query_and_referenced_delete(client, admin_token):
    h = auth(admin_token)
    assert len(client.get("/api/admin/students", headers=h).json()["data"]) == 12
    # 多条件查询
    rows = client.get("/api/admin/students", params={"class_id": 1, "s_status": "在读"}, headers=h).json()["data"]
    assert len(rows) == 5 and all(r["class_id"] == 1 for r in rows)
    assert client.get("/api/admin/students", params={"keyword": "王五"}, headers=h).json()["data"][0]["student_id"] == "20241104003"
    assert len(client.get("/api/admin/students", params={"s_status": "休学"}, headers=h).json()["data"]) == 1

    create = client.post("/api/admin/students", headers=h, json={
        "student_id": "20249999001", "s_name": "测试学生", "gender": "女", "birth_date": "2006-01-02",
        "class_id": 3, "phone": "13900000001", "s_status": "在读"})
    assert create.status_code == 200, create.text
    assert create.json()["data"]["class_name"] == "数据科学2401班"
    # 学号格式校验
    bad_id = client.post("/api/admin/students", headers=h, json={
        "student_id": "12345", "s_name": "格式错误", "gender": "男", "class_id": 3})
    assert bad_id.status_code == 422 and bad_id.json()["code"] == "E_PARAM"
    dup = client.post("/api/admin/students", headers=h, json={
        "student_id": "20249999001", "s_name": "重复学号", "gender": "男", "class_id": 3})
    assert dup.status_code == 400 and dup.json()["code"] == "E_STUDENT_DUPLICATE"

    update = client.put("/api/admin/students/20249999001", headers=h, json={
        "s_name": "测试学生改", "gender": "女", "birth_date": "2006-02-03",
        "class_id": 3, "phone": "13900000002", "s_status": "休学"})
    assert update.status_code == 200
    assert update.json()["data"]["s_status"] == "休学" and update.json()["data"]["s_name"] == "测试学生改"

    reset = client.post("/api/admin/students/20249999001/reset-password", headers=h)
    assert reset.status_code == 200 and "Demo@1234" in reset.json()["message"]

    # 已选课学生不能直接删除（RESTRICT）
    ref = client.delete("/api/admin/students/20241104001", headers=h)
    assert ref.status_code == 409 and ref.json()["code"] == "E_DB_REFERENCED"

    assert client.delete("/api/admin/students/20249999001", headers=h).status_code == 200


def test_teacher_crud_multi_query_and_reset(client, admin_token):
    h = auth(admin_token)
    assert len(client.get("/api/admin/teachers", headers=h).json()["data"]) == 4
    assert len(client.get("/api/admin/teachers", params={"title": "教授"}, headers=h).json()["data"]) == 1
    assert len(client.get("/api/admin/teachers", params={"dept": "计算机"}, headers=h).json()["data"]) >= 1

    create = client.post("/api/admin/teachers", headers=h, json={
        "teacher_id": "T9999999", "t_name": "测试教师", "title": "讲师", "dept": "测试学院"})
    assert create.status_code == 200, create.text
    dup = client.post("/api/admin/teachers", headers=h, json={
        "teacher_id": "T9999999", "t_name": "重复教师", "title": "讲师", "dept": "测试学院"})
    assert dup.status_code == 400 and dup.json()["code"] == "E_TEACHER_DUPLICATE"
    # 职称枚举校验
    bad = client.post("/api/admin/teachers", headers=h, json={
        "teacher_id": "T9999998", "t_name": "非法职称", "title": "院士", "dept": "测试"})
    assert bad.status_code == 422

    update = client.put("/api/admin/teachers/T9999999", headers=h, json={
        "t_name": "测试教师改", "title": "副教授", "dept": "新学院"})
    assert update.status_code == 200 and update.json()["data"]["title"] == "副教授"
    assert client.post("/api/admin/teachers/T9999999/reset-password", headers=h).status_code == 200

    ref = client.delete("/api/admin/teachers/T0000001", headers=h)
    assert ref.status_code == 409 and ref.json()["code"] == "E_DB_REFERENCED"
    assert client.delete("/api/admin/teachers/T9999999", headers=h).status_code == 200


def test_course_crud_and_prerequisite_cycle_detection(client, admin_token):
    h = auth(admin_token)
    courses = client.get("/api/admin/courses", headers=h).json()["data"]
    assert len(courses) == 8
    assert len(client.get("/api/admin/courses", params={"course_type": "选修"}, headers=h).json()["data"]) == 2
    assert client.get("/api/admin/courses", params={"keyword": "数据库"}, headers=h).json()["data"][0]["course_id"] == "CS2001"

    create = client.post("/api/admin/courses", headers=h, json={
        "course_id": "ZZ9101", "course_name": "测试课程", "credit": 2, "course_type": "选修", "hours": 32})
    assert create.status_code == 200, create.text
    # 课程编号格式校验
    bad = client.post("/api/admin/courses", headers=h, json={
        "course_id": "BAD", "course_name": "非法编号", "credit": 2, "course_type": "选修", "hours": 32})
    assert bad.status_code == 422
    dup = client.post("/api/admin/courses", headers=h, json={
        "course_id": "ZZ9101", "course_name": "重复课程", "credit": 2, "course_type": "选修", "hours": 32})
    assert dup.status_code == 400 and dup.json()["code"] == "E_COURSE_DUPLICATE"

    update = client.put("/api/admin/courses/ZZ9101", headers=h, json={
        "course_name": "测试课程改", "credit": 3, "course_type": "必修", "hours": 48})
    assert update.status_code == 200 and update.json()["data"]["credit"] == 3

    # 先修关系：新增、重复、自环、环路校验、删除
    add = client.post("/api/admin/prerequisites", headers=h, json={"course_id": "ZZ9101", "prereq_course_id": "CS1001"})
    assert add.status_code == 200, add.text
    dup_pr = client.post("/api/admin/prerequisites", headers=h, json={"course_id": "ZZ9101", "prereq_course_id": "CS1001"})
    assert dup_pr.status_code == 400 and dup_pr.json()["code"] == "E_PREREQ_DUPLICATE"
    self_pr = client.post("/api/admin/prerequisites", headers=h, json={"course_id": "ZZ9101", "prereq_course_id": "ZZ9101"})
    assert self_pr.status_code == 400 and self_pr.json()["code"] == "E_PREREQ_SELF"
    # ZZ9101 依赖 CS1001；若再让 CS1001 依赖 ZZ9101 会形成 A→B→A 环路
    cycle = client.post("/api/admin/prerequisites", headers=h, json={"course_id": "CS1001", "prereq_course_id": "ZZ9101"})
    assert cycle.status_code == 400 and cycle.json()["code"] == "E_PREREQ_CYCLE"
    listed = client.get("/api/admin/prerequisites", params={"course_id": "ZZ9101"}, headers=h).json()["data"]
    assert len(listed) == 1 and listed[0]["prereq_course_id"] == "CS1001"

    rem = client.delete("/api/admin/prerequisites", params={"course_id": "ZZ9101", "prereq_course_id": "CS1001"}, headers=h)
    assert rem.status_code == 200
    # 被教学班/先修关系引用的课程不可删除
    ref = client.delete("/api/admin/courses/CS1001", headers=h)
    assert ref.status_code == 409 and ref.json()["code"] == "E_DB_REFERENCED"
    assert client.delete("/api/admin/courses/ZZ9101", headers=h).status_code == 200


def test_offering_crud_multi_query_and_capacity_guard(client, admin_token):
    h = auth(admin_token)
    assert len(client.get("/api/admin/offerings", headers=h).json()["data"]) == 10
    assert len(client.get("/api/admin/offerings", params={"term": "2026春"}, headers=h).json()["data"]) == 5
    assert len(client.get("/api/admin/offerings", params={"teacher_id": "T0000001"}, headers=h).json()["data"]) == 4

    create = client.post("/api/admin/offerings", headers=h, json={
        "course_id": "GE1001", "teacher_id": "T0000004", "term": "2026秋",
        "capacity": 20, "classroom": "主楼101", "schedule": "周一1-2节"})
    assert create.status_code == 200, create.text
    offering_id = create.json()["data"]["offering_id"]
    assert create.json()["data"]["enrolled_count"] == 0
    dup = client.post("/api/admin/offerings", headers=h, json={
        "course_id": "GE1001", "teacher_id": "T0000004", "term": "2026秋", "capacity": 30})
    assert dup.status_code == 400 and dup.json()["code"] == "E_DB_DUPLICATE"

    update = client.put(f"/api/admin/offerings/{offering_id}", headers=h, json={
        "course_id": "GE1001", "teacher_id": "T0000004", "term": "2026秋",
        "capacity": 25, "classroom": "主楼102", "schedule": "周一3-4节"})
    assert update.status_code == 200 and update.json()["data"]["capacity"] == 25

    # 将已有 3 人选的 offering 5 容量缩到 1，触发器 E402 拒绝
    shrink = client.put("/api/admin/offerings/5", headers=h, json={
        "course_id": "CS1002", "teacher_id": "T0000003", "term": "2026春",
        "capacity": 1, "classroom": "主楼402", "schedule": "周一3-4节,周三1-2节"})
    assert shrink.status_code == 409 and shrink.json()["code"] == "E402"

    # 已有选课记录的教学班不可删除
    ref = client.delete("/api/admin/offerings/5", headers=h)
    assert ref.status_code == 409 and ref.json()["code"] == "E_DB_REFERENCED"
    assert client.delete(f"/api/admin/offerings/{offering_id}", headers=h).status_code == 200
    # 不存在的课程/教师
    missing = client.post("/api/admin/offerings", headers=h, json={
        "course_id": "ZZ0000", "teacher_id": "T0000001", "term": "2026秋", "capacity": 10})
    assert missing.status_code == 404 and missing.json()["code"] == "E_NOT_FOUND"


def test_admin_overview_counts(client, admin_token):
    data = client.get("/api/admin/overview", headers=auth(admin_token)).json()["data"]
    counts = data["counts"]
    assert counts["student_count"] == 12
    assert counts["teacher_count"] == 4
    assert counts["course_count"] == 8
    assert counts["offering_count"] == 10
    assert counts["enrollment_count"] == 29
    assert counts["warning_count"] == 1
    assert data["current_term"] == "2026春"