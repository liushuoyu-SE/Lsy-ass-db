-- ============================================================================
-- 应用数据库服务账号初始化脚本（丙）
-- 用途：为 Web 应用创建最小权限数据库账号 app_service，供后端连接使用。
-- 执行方式（在 01-源代码 目录下）：
--   mysql -u root -p < scripts/init_app_account.sql
-- 说明：
--   1. 甲已在 07_security.sql 中建立 app_admin/app_teacher/app_student 三个角色账号；
--      本应用在应用层完成 RBAC 登录与权限控制，使用统一的 service 账号访问数据库，
--      仅授予业务必需的最小权限（表 CRUD、视图查询、三个存储过程 EXECUTE）；
--   2. 不授予 DROP/ALTER/CREATE 等 DDL 权限，也不授予 GRANT 权限；
--   3. 如修改了口令，请同步设置环境变量 DB_USER / DB_PASSWORD。
-- ============================================================================
CREATE USER IF NOT EXISTS 'app_service'@'%' IDENTIFIED BY 'AppService@2026';
ALTER USER 'app_service'@'%' IDENTIFIED BY 'AppService@2026';

GRANT SELECT, INSERT, UPDATE, DELETE ON student_course_db.* TO 'app_service'@'%';
GRANT EXECUTE ON student_course_db.* TO 'app_service'@'%';

FLUSH PRIVILEGES;
SELECT 'init_app_account.sql 执行完成：app_service 账号已就绪' AS 执行结果;