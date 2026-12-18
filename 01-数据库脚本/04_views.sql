/* ============================================================================
   文件名称 : 04_views.sql
   所属课题 : 课题四 —— 学生学业与选课管理系统
   负责成员 : 甲（数据库方向）
   文件用途 : 创建系统全部视图（任务书复杂性要求第 3 条"复杂查询与统计"）
   执行顺序 : 第 4 个执行（依赖 02 的表结构）
   设计说明 :
     1. 视图的作用：① 封装复杂多表 JOIN，让应用层/报表层不重复造 SQL；
                    ② 权限隔离——学生角色只授予成绩单等视图，不授予基表
                       （见 07_security.sql）；
     2. 学业预警规则：已完成课程中不及格学分累计 ≥ 12 学分即列入预警名单
        （阈值可按教务规定在视图定义处修改）；
     3. 缓考口径：grade_status = '缓考' 的记录不计入成绩统计、排名与预警；
        缺考由存储过程写为 0 分，正常计入不及格；
     4. 加权平均绩点按该生全部已出分（非缓考）课程加权计算，而非只算不及格课程；
     5. 安全说明：MySQL 视图默认 SQL SECURITY DEFINER，且不支持行级过滤，
        "学生只能看本人数据"由应用层参数化查询追加学号条件实现（详见 07 注释）。
   ============================================================================ */

USE student_course_db;

-- ============================================================================
-- 视图 1：v_student_transcript  学生个人成绩单
--   用途：学生端"我的成绩单"页面。一行 = 某学生某学期某门课的成绩，
--         含学分、成绩、按百分制折算的绩点。
--   绩点折算规则（保留视图内便于统一修改）：
--     ≥90 → 4.0 ；85~89 → 3.7 ；82~84 → 3.3 ；78~81 → 3.0 ；
--     75~77 → 2.7 ；72~74 → 2.3 ；68~71 → 2.0 ；64~67 → 1.5 ；
--     60~63 → 1.0 ；<60 或缺考 → 0；缓考未出分 → NULL
-- ============================================================================
DROP VIEW IF EXISTS v_student_transcript;
CREATE VIEW v_student_transcript AS
SELECT  e.student_id                                   AS 学号,
        s.s_name                                       AS 姓名,
        c.class_name                                   AS 班级,
        off.term                                       AS 学期,
        co.course_id                                   AS 课程编号,
        co.course_name                                 AS 课程名称,
        co.credit                                      AS 学分,
        co.course_type                                 AS 课程性质,
        t.t_name                                       AS 任课教师,
        e.grade                                        AS 成绩,
        e.grade_status                                 AS 成绩状态,
        CASE
            WHEN e.grade IS NULL OR e.grade_status = '缓考' THEN NULL
            WHEN e.grade >= 90                         THEN 4.0
            WHEN e.grade >= 85                         THEN 3.7
            WHEN e.grade >= 82                         THEN 3.3
            WHEN e.grade >= 78                         THEN 3.0
            WHEN e.grade >= 75                         THEN 2.7
            WHEN e.grade >= 72                         THEN 2.3
            WHEN e.grade >= 68                         THEN 2.0
            WHEN e.grade >= 64                         THEN 1.5
            WHEN e.grade >= 60                         THEN 1.0
            ELSE 0.0
        END                                            AS 绩点
FROM t_enrollment e
JOIN t_student        s   ON s.student_id      = e.student_id
JOIN t_class          c   ON c.class_id        = s.class_id
JOIN t_course_offering off ON off.offering_id  = e.offering_id
JOIN t_course         co  ON co.course_id      = off.course_id
JOIN t_teacher        t   ON t.teacher_id      = off.teacher_id;

-- ============================================================================
-- 视图 2：v_class_score_summary  班级成绩汇总
--   用途：管理员端"班级成绩单汇总"页面。按 班级+教学班 分组，
--         输出已出分人数、平均分、最高分、最低分、及格率。
--   说明：只统计已出分且非缓考的记录；按课程编号分组，避免同名课程混淆。
-- ============================================================================
DROP VIEW IF EXISTS v_class_score_summary;
CREATE VIEW v_class_score_summary AS
SELECT  c.class_id                                     AS 班级编号,
        c.class_name                                   AS 班级,
        off.term                                       AS 学期,
        co.course_id                                   AS 课程编号,
        co.course_name                                 AS 课程名称,
        COUNT(*)                                       AS 已出分人数,
        ROUND(AVG(e.grade), 1)                         AS 平均分,
        MAX(e.grade)                                   AS 最高分,
        MIN(e.grade)                                   AS 最低分,
        -- 及格率：及格人数 / 已出分人数，百分数保留 2 位
        ROUND(SUM(CASE WHEN e.grade >= 60 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS 及格率
FROM t_enrollment e
JOIN t_student        s   ON s.student_id     = e.student_id
JOIN t_class          c   ON c.class_id       = s.class_id
JOIN t_course_offering off ON off.offering_id = e.offering_id
JOIN t_course         co  ON co.course_id     = off.course_id
WHERE e.grade IS NOT NULL AND e.grade_status <> '缓考'
GROUP BY c.class_id, c.class_name, off.term, co.course_id, co.course_name;

-- ============================================================================
-- 视图 3：v_course_ranking  教学班内成绩排名
--   用途：学生查"我的排名"、教师查成绩分布。使用 MySQL 8 窗口函数
--   RANK()：同分同名次，下一个名次跳号（标准竞赛排名规则）。
-- ============================================================================
DROP VIEW IF EXISTS v_course_ranking;
CREATE VIEW v_course_ranking AS
SELECT  e.offering_id                                  AS 教学班编号,
        co.course_name                                 AS 课程名称,
        off.term                                       AS 学期,
        e.student_id                                   AS 学号,
        s.s_name                                       AS 姓名,
        e.grade                                        AS 成绩,
        RANK() OVER (PARTITION BY e.offering_id
                     ORDER BY e.grade DESC)            AS 班内排名
FROM t_enrollment e
JOIN t_student         s  ON s.student_id     = e.student_id
JOIN t_course_offering off ON off.offering_id = e.offering_id
JOIN t_course          co ON co.course_id     = off.course_id
WHERE e.grade IS NOT NULL AND e.grade_status <> '缓考';

-- ============================================================================
-- 视图 4：v_academic_warning  学业预警名单
--   用途：任务书功能要求第 5 条——"对不及格学分累计达到阈值的学生
--         生成学业预警名单"。
--   规则：已完成课程（已出分且非缓考）中 grade < 60 的课程学分合计 ≥ 12
--         即预警；加权平均绩点按该生全部已出分课程加权计算。
-- ============================================================================
DROP VIEW IF EXISTS v_academic_warning;
CREATE VIEW v_academic_warning AS
SELECT  s.student_id                                   AS 学号,
        s.s_name                                       AS 姓名,
        c.class_name                                   AS 班级,
        SUM(CASE WHEN e.grade < 60 THEN 1 ELSE 0 END)  AS 不及格门数,
        SUM(CASE WHEN e.grade < 60 THEN co.credit ELSE 0 END) AS 不及格学分,
        ROUND(SUM(co.credit * CASE
              WHEN e.grade >= 90 THEN 4.0 WHEN e.grade >= 85 THEN 3.7
              WHEN e.grade >= 82 THEN 3.3 WHEN e.grade >= 78 THEN 3.0
              WHEN e.grade >= 75 THEN 2.7 WHEN e.grade >= 72 THEN 2.3
              WHEN e.grade >= 68 THEN 2.0 WHEN e.grade >= 64 THEN 1.5
              WHEN e.grade >= 60 THEN 1.0 ELSE 0.0 END) / SUM(co.credit), 2)
                                                       AS 加权平均绩点
FROM t_enrollment e
JOIN t_student s  ON s.student_id = e.student_id
JOIN t_class   c  ON c.class_id   = s.class_id
JOIN t_course_offering off ON off.offering_id = e.offering_id
JOIN t_course  co ON co.course_id = off.course_id
WHERE e.grade IS NOT NULL AND e.grade_status <> '缓考'
GROUP BY s.student_id, s.s_name, c.class_name
HAVING SUM(CASE WHEN e.grade < 60 THEN co.credit ELSE 0 END) >= 12;

-- ============================================================================
-- 视图 5：v_offering_quota  开课余量查询
--   用途：学生选课界面列表。直接展示"容量/已选/余量/是否可选"，
--         余量为 0 的教学班前端置灰，减少无效提交。
-- ============================================================================
DROP VIEW IF EXISTS v_offering_quota;
CREATE VIEW v_offering_quota AS
SELECT  off.offering_id                                AS 教学班编号,
        co.course_id                                   AS 课程编号,
        co.course_name                                 AS 课程名称,
        co.credit                                      AS 学分,
        t.t_name                                       AS 任课教师,
        off.term                                       AS 学期,
        off.classroom                                  AS 地点,
        off.schedule                                   AS 时间,
        off.capacity                                   AS 容量,
        off.enrolled_count                             AS 已选人数,
        off.capacity - off.enrolled_count              AS 剩余名额,
        (off.enrolled_count < off.capacity)            AS 是否可选
FROM t_course_offering off
JOIN t_course  co ON co.course_id = off.course_id
JOIN t_teacher t  ON t.teacher_id = off.teacher_id;

SELECT '04_views.sql 执行完成：5 个视图已创建' AS 执行结果;