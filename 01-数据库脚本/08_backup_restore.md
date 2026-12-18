# 备份与恢复方案（课题四 · 学生学业与选课管理系统）

对应任务书 4.1 第 4 条"备份恢复方案"要求，由甲（数据库方向）整理。

## 1. 全量备份（mysqldump，建议每日凌晨定时执行）

```bash
# 全库备份（含建库语句、建表语句、数据、触发器、存储过程）
mysqldump -u root -p \
    --single-transaction --routines --triggers --databases \
    student_course_db > backup_student_course_$(date +%F).sql
```

- `--single-transaction`：InnoDB 一致性快照备份，不锁表，选课期间可安全执行；
- `--routines --triggers`：把存储过程和触发器一并导出，缺了这两个参数恢复后业务逻辑会丢失；
- `--databases`：导出文件中会包含 `CREATE DATABASE` 与 `USE student_course_db` 语句，恢复时不必再手工指定库名；
- 说明：`mysqldump` 备份的是业务库对象与数据，**不包含 MySQL 账号与角色**（`app_admin` / `app_teacher` / `app_student` 等），账号权限需另行保存 `07_security.sql` 或在目标实例重新执行；如需连同账号一起备份，可在维护窗口使用 `mysqldump --all-databases` 或在副本实例克隆。

## 2. 恢复

### 方式 A：使用带 `--databases` 的全量备份（推荐）

```bash
# 若目标实例已有同名库且结构与备份冲突，先确认并清理：
# mysql -u root -p -e "DROP DATABASE IF EXISTS student_course_db;"

# 恢复（备份文件内含 CREATE DATABASE / USE，无需指定库名）
mysql -u root -p < backup_student_course_2026-12-18.sql
```

### 方式 B：如果导出时没有加 `--databases`

此时备份文件中不含 `USE` 语句，恢复命令**必须显式指定目标数据库**：

```bash
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS student_course_db DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -u root -p student_course_db < backup_student_course_2026-12-18.sql
```

### 恢复后验证

```sql
USE student_course_db;
SHOW TABLES;                              -- 应为 8 张表
SELECT COUNT(*) FROM t_enrollment;        -- 示例：初始数据应为 29 条选课记录
SELECT * FROM v_academic_warning;         -- 应能查出预警名单（初始数据仅王五）
CALL sp_enroll('20241104005', 6);         -- 过程可正常调用（验证触发器/过程已恢复）
```

## 3. binlog 增量备份（误删除恢复到任意时间点）

```bash
# 确认 binlog 已开启：SHOW VARIABLES LIKE 'log_bin';（结果应为 ON）
# 查看 binlog 文件列表：SHOW BINARY LOGS;

# 将指定时间段内的 binlog 事件应用到业务库（可指定多个 binlog 文件）
mysqlbinlog --start-datetime="2026-12-18 00:00:00" \
            --stop-datetime="2026-12-18 12:00:00" \
            /var/lib/mysql/binlog.000001 \
            /var/lib/mysql/binlog.000002 | mysql -u root -p student_course_db
```

- 恢复流程：先还原最近一次全量备份，再按时间顺序重放该备份之后的 binlog，可恢复到误操作前的任意时间点；
- binlog 为二进制日志，需 `REPLICATION SLAVE` / `REPLICATION CLIENT` 权限读取，生产环境由 DBA 统一管理。

## 4. 备份策略建议

| 备份类型 | 频率 | 保留期 | 工具 |
|---|---|---|---|
| 全量备份 | 每日 02:00 | 30 天 | mysqldump + crontab |
| binlog 增量 | 实时（MySQL 自带） | 7 天 | mysqlbinlog |
| 异地备份 | 每周拷贝至另一台主机 | 90 天 | rsync/scp |

## 5. 恢复演练与注意事项

1. 建议每学期选课高峰前做一次恢复演练：在测试实例导入全量备份 + binlog，核对表记录数、视图结果、存储过程调用是否正常；
2. 恢复前务必确认目标实例与备份的 MySQL 版本、字符集/排序规则一致（本系统要求 MySQL 8.0.16+、utf8mb4 / utf8mb4_unicode_ci）；
3. 全量备份期间若发生 DDL 变更（如修改表结构），应在变更前后各做一次全量备份；
4. 备份文件属敏感数据（含学生信息摘要），应限制访问权限并妥善保管。