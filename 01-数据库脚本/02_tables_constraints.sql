/* ============================================================================
   文件名称 : 02_tables_constraints.sql
   所属课题 : 课题四 —— 学生学业与选课管理系统
   负责成员 : 甲（数据库方向）
   文件用途 : 创建全部数据表、主外键、唯一约束、CHECK 约束与默认值
   执行顺序 : 第 2 个执行（依赖 01 创建的数据库）
   运行环境 : MySQL 8.0.16+（CHECK 约束自 8.0.16 起生效）
   设计说明 :
     1. 所有表名使用 t_ 前缀，字段名使用小写下划线命名，便于阅读；
     2. 涉及金额/成绩等关键数值一律使用 DECIMAL，避免 FLOAT 舍入误差；
     3. 多对多关系（选课、先修）拆为中间表，符合 3NF（详见关系模式说明文档）；
     4. 业务规则同时落地在两层：
        - CHECK 约束 / UNIQUE 约束：数据库兜底，任何途径写入都逃不过；
        - 触发器 / 存储过程：见 05 号脚本，负责跨表的事务性校验；
     5. 排序规则统一：数据库默认 utf8mb4_unicode_ci，各表显式声明 COLLATE，
        保证表字段、存储过程参数、局部变量比较时排序规则一致；
     6. 学号统一为 11 位数字（如 20241104001），所有引用学号的列均为 CHAR(11)；
     7. t_enrollment 的外键采用 ON DELETE RESTRICT：学生/教学班一旦有选课记录
        禁止直接删除（学生离校用 s_status 软状态），避免外键级联删除绕过
        触发器导致 enrolled_count 账实不符。
   ============================================================================ */

USE student_course_db;

/* 建表统一关闭外键检查，允许脚本任意顺序重复执行（先建表、后建外键也可） */
SET FOREIGN_KEY_CHECKS = 0;

-- ============================================================================
-- 表 1：t_class  班级表
-- 一个班级包含多名学生（1 : n），班级是学生的重要分组维度，
-- 班级成绩汇总、学业预警统计都以此表为分组依据。
-- ============================================================================
DROP TABLE IF EXISTS t_class;
CREATE TABLE t_class (
    class_id      INT UNSIGNED     NOT NULL AUTO_INCREMENT COMMENT '班级编号（代理主键）',
    class_name    VARCHAR(50)      NOT NULL                COMMENT '班级全称，如"软件工程2401班"',
    major         VARCHAR(50)      NOT NULL                COMMENT '所属专业',
    grade         SMALLINT UNSIGNED NOT NULL               COMMENT '入学年级，如 2024',
    advisor       VARCHAR(20)      NULL                    COMMENT '班主任姓名',
    -- 同一专业同一年级不允许出现同名班级，防止重复建班
    CONSTRAINT uq_class_name UNIQUE (class_name),
    -- 年级取值限定在合理区间内（2000 ~ 2100）
    CONSTRAINT ck_class_grade CHECK (grade BETWEEN 2000 AND 2100),
    PRIMARY KEY (class_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='班级信息表';

-- ============================================================================
-- 表 2：t_student  学生表
-- 系统角色之一：学生。password_hash 存放应用层加密后的摘要（见 07 安全脚本注释），
-- 数据库层绝不存明文密码。
-- ============================================================================
DROP TABLE IF EXISTS t_student;
CREATE TABLE t_student (
    student_id    CHAR(11)         NOT NULL                COMMENT '学号（业务主键，11 位数字，如 20241104001）',
    s_name        VARCHAR(20)      NOT NULL                COMMENT '学生姓名',
    gender        ENUM('男','女')  NOT NULL DEFAULT '男'   COMMENT '性别',
    birth_date    DATE             NULL                    COMMENT '出生日期',
    class_id      INT UNSIGNED     NOT NULL                COMMENT '所属班级，外键 → t_class',
    phone         VARCHAR(20)      NULL                    COMMENT '联系电话',
    password_hash VARCHAR(64)      NOT NULL                COMMENT '登录口令摘要（应用层 SHA-256+盐，禁止明文）',
    s_status      ENUM('在读','休学','退学','毕业') NOT NULL DEFAULT '在读' COMMENT '学籍状态，仅"在读"允许选课',
    created_at    DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '建档时间',
    -- 学号长度固定为 11 位数字（正则校验，防止脏数据）
    CONSTRAINT ck_student_id  CHECK (student_id REGEXP '^[0-9]{11}$'),
    CONSTRAINT uq_student_name_class UNIQUE (s_name, class_id),  -- 同班不允许重名（业务简化）
    PRIMARY KEY (student_id),
    CONSTRAINT fk_student_class FOREIGN KEY (class_id)
        REFERENCES t_class (class_id)      -- 引用班级表主键
        ON DELETE RESTRICT ON UPDATE CASCADE  -- 班级有学生时不允许删除班级
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='学生信息表';

-- ============================================================================
-- 表 3：t_teacher  教师表
-- 系统角色之二：教师，负责开课（教学班）与成绩录入。
-- ============================================================================
DROP TABLE IF EXISTS t_teacher;
CREATE TABLE t_teacher (
    teacher_id    CHAR(8)          NOT NULL                COMMENT '教师工号（业务主键）',
    t_name        VARCHAR(20)      NOT NULL                COMMENT '教师姓名',
    title         ENUM('助教','讲师','副教授','教授') NULL   COMMENT '职称',
    dept          VARCHAR(50)      NULL                    COMMENT '所属院系',
    password_hash VARCHAR(64)      NOT NULL                COMMENT '登录口令摘要（同学生表）',
    PRIMARY KEY (teacher_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='教师信息表';

-- ============================================================================
-- 表 4：t_admin  管理员表
-- 系统角色之三：教务管理员，负责基础数据维护与学业预警管理。
-- 系统共 3 类角色，满足任务书"两类以上用户角色"的复杂性要求。
-- ============================================================================
DROP TABLE IF EXISTS t_admin;
CREATE TABLE t_admin (
    admin_id      INT UNSIGNED     NOT NULL AUTO_INCREMENT COMMENT '管理员编号',
    a_name        VARCHAR(20)      NOT NULL                COMMENT '管理员姓名',
    account       VARCHAR(30)      NOT NULL                COMMENT '登录账号',
    password_hash VARCHAR(64)      NOT NULL                COMMENT '登录口令摘要',
    CONSTRAINT uq_admin_account UNIQUE (account),          -- 登录账号全局唯一
    PRIMARY KEY (admin_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='教务管理员表';

-- ============================================================================
-- 表 5：t_course  课程表
-- 课程是"教学内容"的静态定义（学分、类型），与"谁在哪个学期开设"
-- （t_course_offering）分离——这是本设计的核心拆分，见 3NF 说明文档。
-- ============================================================================
DROP TABLE IF EXISTS t_course;
CREATE TABLE t_course (
    course_id     CHAR(8)          NOT NULL                COMMENT '课程编号（业务主键，如 CS2101）',
    course_name   VARCHAR(50)      NOT NULL                COMMENT '课程名称',
    credit        TINYINT UNSIGNED NOT NULL                COMMENT '学分（1~10）',
    course_type   ENUM('必修','选修') NOT NULL DEFAULT '选修' COMMENT '课程性质',
    hours         SMALLINT UNSIGNED NOT NULL DEFAULT 0    COMMENT '总学时',
    -- 学分必须在 1~10 之间；学时上限 200；课程编号格式为 2 字母 + 4 位数字
    CONSTRAINT ck_course_credit CHECK (credit BETWEEN 1 AND 10),
    CONSTRAINT ck_course_hours  CHECK (hours <= 200),
    CONSTRAINT ck_course_id     CHECK (course_id REGEXP '^[A-Z]{2}[0-9]{4}$'),
    PRIMARY KEY (course_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='课程信息表';

-- ============================================================================
-- 表 6：t_prerequisite  先修关系表（课程自联系的多对多中间表）
-- 复杂性要求之一：先修课程校验。学生选"数据结构"前必须已通过
-- "高级语言程序设计"——本表即先修关系的载体。
-- 注：MySQL 8 规定，带 CHECK 约束的列不能同时用于带 CASCADE 动作的外键，
--     因此这里的外键使用 RESTRICT（被先修关系引用的课程禁止直接删除），
--     保留自环 CHECK 约束由数据库兜底拦截"自己以自己为先修课"。
-- ============================================================================
DROP TABLE IF EXISTS t_prerequisite;
CREATE TABLE t_prerequisite (
    course_id         CHAR(8)  NOT NULL COMMENT '被限定课程（后继课），如"数据结构"',
    prereq_course_id  CHAR(8)  NOT NULL COMMENT '先修课程，如"高级语言程序设计"',
    -- 一条先修关系 = (后继课, 先修课) 对，联合主键天然防重复录入
    PRIMARY KEY (course_id, prereq_course_id),
    CONSTRAINT fk_prereq_course  FOREIGN KEY (course_id)
        REFERENCES t_course (course_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_prereq_precourse FOREIGN KEY (prereq_course_id)
        REFERENCES t_course (course_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    -- 一门课不能以自己为先修课（自环校验）
    CONSTRAINT ck_prereq_self CHECK (course_id <> prereq_course_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='课程先修关系表';

-- ============================================================================
-- 表 7：t_course_offering  开课（教学班）表
-- "课程"的某学期某教师的具体开设，是选课的直接对象。
--   - capacity / enrolled_count：容量与已选人数，选课并发控制的关键字段
--     （存储过程中会用 FOR UPDATE 锁定本行再判断容量，见 05 脚本）；
--   - enrolled_count 与实际选课记录数由触发器自动维护，保证账实一致；
--   - CHECK 约束兜底：已选人数绝不允许超过容量。
-- ============================================================================
DROP TABLE IF EXISTS t_course_offering;
CREATE TABLE t_course_offering (
    offering_id    INT UNSIGNED     NOT NULL AUTO_INCREMENT COMMENT '教学班编号（代理主键）',
    course_id      CHAR(8)          NOT NULL                COMMENT '课程编号 → t_course',
    teacher_id     CHAR(8)          NOT NULL                COMMENT '任课教师 → t_teacher',
    term           CHAR(6)          NOT NULL                COMMENT '开课学期，格式"2026春"/"2025秋"',
    capacity       SMALLINT UNSIGNED NOT NULL DEFAULT 60   COMMENT '课程容量（最大选课人数）',
    enrolled_count SMALLINT UNSIGNED NOT NULL DEFAULT 0    COMMENT '已选人数（触发器自动维护，禁止手工改）',
    classroom      VARCHAR(30)      NULL                    COMMENT '上课地点',
    schedule       VARCHAR(60)      NULL                    COMMENT '上课时间，如"周一3-4节"',
    -- 同一学期 + 同一门课 + 同一位教师 = 同一个教学班，不允许重复开设
    CONSTRAINT uq_offering UNIQUE (course_id, teacher_id, term),
    -- 学期格式校验，如 2026春、2025秋
    CONSTRAINT ck_offering_term CHECK (term REGEXP '^20[0-9]{2}(春|秋)$'),
    -- 容量兜底约束：即使绕过存储过程直接写库，也绝不允许超容量
    CONSTRAINT ck_offering_quota CHECK (enrolled_count <= capacity),
    PRIMARY KEY (offering_id),
    CONSTRAINT fk_offering_course  FOREIGN KEY (course_id)
        REFERENCES t_course (course_id)  ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_offering_teacher FOREIGN KEY (teacher_id)
        REFERENCES t_teacher (teacher_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='开课（教学班）表';

-- ============================================================================
-- 表 8：t_enrollment  选课记录（成绩）表 —— 选课与成绩的多对多中间表
-- 本系统最核心的事务表：
--   - grade 为 NULL 表示课程尚未结束/缓考未出分，有值表示已录入成绩；
--   - 成绩使用 DECIMAL(5,1) 而非 FLOAT，保证绩点计算无舍入误差；
--   - (offering_id, student_id) 唯一约束 = "同一学生不能重复选同一教学班"；
--     "同一学期不能重复选同一门课（不同教学班）"由存储过程 sp_enroll 校验；
--   - 外键 ON DELETE RESTRICT：已有选课记录的学生/教学班不允许删除，
--     必须通过退选流程释放名额（由 AFTER DELETE 触发器维护 enrolled_count），
--     避免级联删除不触发触发器而导致已选人数账实不符。
-- ============================================================================
DROP TABLE IF EXISTS t_enrollment;
CREATE TABLE t_enrollment (
    enrollment_id BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT COMMENT '选课记录流水号',
    offering_id   INT UNSIGNED     NOT NULL                COMMENT '教学班 → t_course_offering',
    student_id    CHAR(11)         NOT NULL                COMMENT '学生 → t_student',
    enroll_time   DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '选课时间',
    grade         DECIMAL(5,1)     NULL                    COMMENT '成绩（0~100），NULL=未录入',
    grade_status  ENUM('正常','缺考','缓考') NOT NULL DEFAULT '正常' COMMENT '成绩状态，缺考按 0 分计不及格',
    -- (教学班, 学生) 二元唯一：从数据库层根绝"重复选同一教学班"
    CONSTRAINT uq_enrollment UNIQUE (offering_id, student_id),
    -- 成绩范围兜底校验（存储过程中还有业务校验，这里是最后一道防线）
    CONSTRAINT ck_enrollment_grade CHECK (grade IS NULL OR grade BETWEEN 0 AND 100),
    PRIMARY KEY (enrollment_id),
    CONSTRAINT fk_enroll_offering FOREIGN KEY (offering_id)
        REFERENCES t_course_offering (offering_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_enroll_student  FOREIGN KEY (student_id)
        REFERENCES t_student (student_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='选课与成绩记录表';

-- 恢复外键检查
SET FOREIGN_KEY_CHECKS = 1;

SELECT '02_tables_constraints.sql 执行完成：8 张数据表已创建' AS 执行结果;