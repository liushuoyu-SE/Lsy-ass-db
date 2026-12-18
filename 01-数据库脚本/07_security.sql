/* ============================================================================
   文件名称 : 07_security.sql
   所属课题 : 课题四 —— 学生学业与选课管理系统
   负责成员 : 甲（数据库方向）
   文件用途 : 数据库用户、角色与权限控制（任务书 4.1 第 6 条"安全性"）
   执行顺序 : 第 7 个执行（依赖 02~05 创建的表/视图/存储过程）
   安全设计总述 :
     1. 基于角色的权限控制（RBAC）：建 3 个角色对应系统 3 类用户
        （管理员/教师/学生），业务用户只授予角色，人员变动时只需
        GRANT/REVOKE 角色，无需逐个改权限；
     2. 最小权限原则：
        - 学生角色 → 只读成绩单/排名/余量视图 + 只能调用选课/退选存储过程，
          完全接触不到基表（防越权改成绩、查全班成绩明细）；
        - 教师角色 → 只能调用成绩录入存储过程 + 读教学所需视图；
        - 管理员 → 基表 CRUD，负责基础数据维护；
     3. 已知限制（如实说明）：MySQL 的视图是 SQL SECURITY DEFINER，且不支持
        行级安全策略。学生角色被授予视图后，直接连库仍可查询视图中的全部行；
        存储过程入参也是任意学号。因此"学生只能看/改本人数据"必须由应用层
        在会话中取当前登录学号、以参数化查询传入（如 WHERE 学号 = ?），
        禁止由前端传入任意学号。数据库层负责的是：学生无法触碰基表、
        无法改成绩、无法调用录分过程；
     4. 密码安全：数据库只存哈希摘要，明文口令不落库；
        口令摘要由应用层用 SHA-256(明文+盐) 计算后写入（64 位十六进制），
        登录校验也由应用层比对哈希（盐存于应用配置，不进数据库）；
        本脚本 06 号演示数据中的 DEMO_HASH_ 仅为占位，部署时由应用替换；
     5. SQL 注入防线：应用层一律使用预编译语句/参数化查询
        （JDBC PreparedStatement、MyBatis #{} 等），杜绝字符串拼接 SQL；
        存储过程传参天然参数化，是第二道防线；
     6. 传输安全：生产环境建议开启 MySQL SSL 连接
        （可在 GRANT 后追加 REQUIRE SSL）。
   执行前提 : 使用 root 或具备 CREATE USER / CREATE ROLE 权限的账号执行本脚本
   ============================================================================ */

USE student_course_db;

-- ============================================================================
-- 1. 创建三个角色
--    MySQL 8 角色本质是"用户集合"，授权后可批量授予业务用户
-- ============================================================================
CREATE ROLE IF NOT EXISTS 'role_admin';      -- 教务管理员角色
CREATE ROLE IF NOT EXISTS 'role_teacher';    -- 任课教师角色
CREATE ROLE IF NOT EXISTS 'role_student';    -- 学生角色

-- ============================================================================
-- 2. 角色授权
-- ============================================================================

-- ---------- 管理员：基础数据全权维护（不含系统库） ----------
GRANT SELECT, INSERT, UPDATE, DELETE
  ON student_course_db.* TO 'role_admin';

-- ---------- 教师：录入成绩 + 查看成绩单/排名/汇总 ----------
GRANT EXECUTE ON PROCEDURE student_course_db.sp_input_grade TO 'role_teacher';
GRANT SELECT ON student_course_db.v_student_transcript  TO 'role_teacher';
GRANT SELECT ON student_course_db.v_course_ranking      TO 'role_teacher';
GRANT SELECT ON student_course_db.v_class_score_summary TO 'role_teacher';
GRANT SELECT ON student_course_db.v_offering_quota      TO 'role_teacher';

-- ---------- 学生：查成绩单/排名/余量 + 选课/退选 ----------
-- 注意：学生看不到 v_class_score_summary（全班汇总属教师/管理职责），
--       也不允许直接 SELECT 任何基表；
--       "只看自己数据"的行级过滤由应用层取当前登录学号后作为参数传入
--       （WHERE 学号 = 当前登录学号），详见文件头"已知限制"。
GRANT EXECUTE ON PROCEDURE student_course_db.sp_enroll      TO 'role_student';
GRANT EXECUTE ON PROCEDURE student_course_db.sp_drop_course TO 'role_student';
GRANT SELECT ON student_course_db.v_student_transcript TO 'role_student';
GRANT SELECT ON student_course_db.v_course_ranking     TO 'role_student';
GRANT SELECT ON student_course_db.v_offering_quota     TO 'role_student';

-- ============================================================================
-- 3. 创建业务账号并授予角色
--    实际部署时账号名/密码由项目组统一配置；生产环境建议开启 SSL
-- ============================================================================
CREATE USER IF NOT EXISTS 'app_admin'   @'localhost' IDENTIFIED BY 'Admin@2026';
CREATE USER IF NOT EXISTS 'app_teacher' @'localhost' IDENTIFIED BY 'Teach@2026';
CREATE USER IF NOT EXISTS 'app_student' @'localhost' IDENTIFIED BY 'Stud@2026';

GRANT 'role_admin'   TO 'app_admin'   @'localhost';
GRANT 'role_teacher' TO 'app_teacher' @'localhost';
GRANT 'role_student' TO 'app_student' @'localhost';

-- 角色激活方式二选一：
--   a) 会话级：SET DEFAULT ROLE ALL TO <用户>;（每次连接自动激活，推荐）
--   b) 连接后执行 SET ROLE 'role_student';
SET DEFAULT ROLE ALL TO 'app_admin'   @'localhost';
SET DEFAULT ROLE ALL TO 'app_teacher' @'localhost';
SET DEFAULT ROLE ALL TO 'app_student' @'localhost';

-- ============================================================================
-- 4. 验证权限（可选执行）
--    以 app_student 登录后执行下列语句应分别成功/失败，可作答辩演示：
--    CALL student_course_db.sp_enroll('20241104005', 6);   -- 成功
--    SELECT * FROM student_course_db.t_enrollment;         -- 报错：无权访问基表
--    UPDATE student_course_db.t_enrollment SET grade=100;  -- 报错：无权更新
-- ============================================================================
SHOW GRANTS FOR 'app_student' @'localhost';

SELECT '07_security.sql 执行完成：3 角色 + 3 业务账号权限配置完毕' AS 执行结果;