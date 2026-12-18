# 数据库脚本使用说明（甲·数据库方向｜修正版）

课题：学生学业与选课管理系统（课题四）｜数据库：MySQL 8.0.16+（实测 8.0.46）｜字符集：utf8mb4，排序规则：utf8mb4_unicode_ci

> 本版已修正首版脚本中的阻断性错误：① `t_prerequisite` 的 CHECK 约束与外键 CASCADE 冲突；② 学号 11 位与 `CHAR(10)` 定义不一致；③ 库/表/存储过程排序规则不一致导致全部过程调用报 1267；④ 初始数据违反先修规则；⑤ 成绩录入过程误判、缓考口径、预警绩点、级联删除计数、学分上限并发锁等问题。全部脚本已在干净的 MySQL 8.0.46 按序重跑验证，并据实更新《数据库测试记录.xlsx》（T01~T26）。

## 一、执行顺序（编号即顺序，必须按序执行）

```bash
mysql -u root -p < 01_create_database.sql                        # 建库（会先删除同名旧库）
mysql -u root -p student_course_db < 02_tables_constraints.sql   # 建表与约束
mysql -u root -p student_course_db < 03_indexes.sql              # 索引
mysql -u root -p student_course_db < 04_views.sql                # 视图
mysql -u root -p student_course_db < 05_triggers_procedures.sql  # 触发器/存储过程
mysql -u root -p student_course_db < 06_initial_data.sql         # 初始数据
mysql -u root -p student_course_db < 07_security.sql             # 角色/账号/权限
```

也可在客户端中按顺序 `source 01_create_database.sql;` 逐个执行（每个会话先 `USE student_course_db;`）。
`08_backup_restore.md` 为备份恢复方案文档，不需要用 mysql 执行。

## 二、文件清单

| 文件 | 内容 | 对应任务书要求 |
|---|---|---|
| 01_create_database.sql | 建库、字符集、排序规则 | 建库脚本 |
| 02_tables_constraints.sql | 8 张表 + 主外键/唯一/CHECK 约束（统一 utf8mb4_unicode_ci，学号 CHAR(11)，外键 ON DELETE RESTRICT） | 建表、完整性约束 |
| 03_indexes.sql | 6 个二级索引 | 索引设计 |
| 04_views.sql | 成绩单/班级汇总/排名/预警/余量 5 个视图 | 复杂查询与统计 |
| 05_triggers_procedures.sql | 4 个触发器 + 选课/退选/录分 3 个事务存储过程 | 触发器、事务与并发 |
| 06_initial_data.sql | 演示数据（自洽：先修关系、满员班、预警学生、休学学生等测试口径齐全） | 初始数据 |
| 07_security.sql | 3 角色 + 3 业务账号 + 最小权限授权 | 安全性 |
| 08_backup_restore.md | 全量备份、恢复、binlog 增量、备份策略 | 备份恢复方案 |
| README_执行说明.md | 本说明 | 使用说明 |

## 三、核心业务规则速查（答辩可能被问）

| 规则 | 落地位置 | 错误码 |
|---|---|---|
| 学号不存在 | sp_enroll ① | E101 |
| 非在读学生不能选课 | sp_enroll ①（学生行锁读取学籍） | E102 |
| 教学班不存在 | sp_enroll ② | E103 |
| 同一学期不能重复选同一门课程（含不同教学班） | sp_enroll ③ + uq_enrollment（同一教学班唯一） | E104 |
| 先修课未通过禁止选课 | sp_enroll ④（已有成绩 ≥60 且非缓考） | E105 |
| 每学期选课 ≤ 25 学分 | sp_enroll ⑤ + 学生行 FOR UPDATE 锁 | E106 |
| 课程容量不能超选 | sp_enroll ⑥ FOR UPDATE + ck_offering_quota + 触发器 | E107 / E402 |
| 选课记录不存在（退选） | sp_drop_course | E201 |
| 成绩已录入不能退选 | sp_drop_course | E202 |
| 成绩必须在 0~100（正常状态；NULL 或越界均拦截） | 存储过程 + CHECK + 触发器 | E301 / E401 |
| 选课记录不存在（录分） | sp_input_grade（先锁行查存在性） | E302 |
| 成绩状态非法 | sp_input_grade 入参校验 | E303 |
| 缺考按 0 分计 | sp_input_grade（grade=0，状态=缺考） | — |
| 缓考暂不出分 | sp_input_grade（grade=NULL，状态=缓考，不计统计/排名/预警） | — |
| 不及格学分 ≥12 学业预警 | v_academic_warning 视图 | — |
| 已有选课记录的学生/教学班禁止直接删除 | t_enrollment 外键 ON DELETE RESTRICT | 1451 |

## 四、数据库端测试快速验证

执行完 06 号脚本后，可直接运行以下语句对照预期结果（完整 26 条见《数据库测试记录.xlsx》）：

```sql
-- T01 查预警名单：应只有 20241104003 王五（不及格 4 门、14 学分、加权平均绩点 0.00）
SELECT * FROM v_academic_warning;

-- T02 重复选课：李娜(002)已在教学班5(数据结构)，应报 [E104]
CALL sp_enroll('20241104002', 5);

-- T03 容量已满：陈晨(501)选教学班5(容量3已满)，应报 [E107]
CALL sp_enroll('20241104501', 5);

-- T04 先修未通过：王五(003) CS1001 仅48分，选教学班10(操作系统)应报 [E105]
CALL sp_enroll('20241104003', 10);

-- T05 成功选课：孙磊(005)已通过 CS1002（65分），选教学班6(数据库原理)应成功，
--   且 t_course_offering.enrolled_count 由 2 自动变为 3
CALL sp_enroll('20241104005', 6);
SELECT offering_id, enrolled_count FROM t_course_offering WHERE offering_id = 6;

-- T06 退选释放名额：退掉后 enrolled_count 由 3 自动回到 2
CALL sp_drop_course('20241104005', 6);

-- T07 权限隔离：用 app_student 登录查基表应被拒绝（ERROR 1142）
-- mysql -u app_student -p
-- SELECT * FROM t_enrollment;   -- 预期报错 1142

-- T08 成绩录入边界：应报 [E301]；重复录入相同成绩应成功不报错
CALL sp_input_grade(1, '20241104001', 120, '正常');   -- [E301]
CALL sp_input_grade(1, '20241104001', 92.0, '正常');  -- 成功（原成绩即92）

-- T09 缺考/缓考：缺考写 0；缓考置 NULL 且不计入统计排名
CALL sp_input_grade(1, '20241104002', NULL, '缺考');
CALL sp_input_grade(1, '20241104004', NULL, '缓考');
```

## 五、备份与恢复方案

详见同目录 `08_backup_restore.md`（全量备份 mysqldump、恢复、binlog 增量备份与备份策略）。

## 六、注意事项

1. 脚本要求 **MySQL 8.0.16+**（CHECK 约束自 8.0.16 起生效；窗口函数、`CREATE ROLE` 均需 8.0+），已在 MySQL 8.0.46 完整验证；
2. 表、字段、存储过程参数与局部变量统一使用 `utf8mb4_unicode_ci`，修改脚本时不要只写 `DEFAULT CHARSET=utf8mb4` 而不写 `COLLATE`，否则会与库默认排序规则不一致导致过程调用报 1267；
3. 学号统一为 **11 位数字**（如 20241104001），所有学号列、过程参数、正则校验、数据字典必须同步为 11 位；
4. 06 号脚本重复执行前无需手工清库也可重跑（但会撞唯一键），如需重灌请先执行 01 号脚本重建数据库；
5. `enrolled_count` 由触发器维护，任何情况下不要手工 UPDATE 该字段；`t_enrollment` 外键为 `ON DELETE RESTRICT`，删除学生/教学班前必须先按流程退选清空选课记录；
6. 演示数据中的 `DEMO_HASH_...` 仅为口令摘要占位值，真实部署由应用层用 SHA-256(明文+盐) 生成 64 位十六进制写入；
7. 安全边界：学生角色无法访问基表、无法调用录分过程；但 MySQL 视图不支持行级过滤，`v_student_transcript` 等视图的“只看本人数据”必须由应用层从会话取当前登录学号并参数化查询，禁止前端传入任意学号；
8. 已知限制（如实声明）：课表 `schedule` 为文本字段，时间冲突校验尚未在数据库层实现；重修/补考成绩认定规则按历次不及格学分累加（尚未按课程去重抵扣）。