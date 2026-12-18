/* ============================================================================
   文件名称 : 05_triggers_procedures.sql
   所属课题 : 课题四 —— 学生学业与选课管理系统
   负责成员 : 甲（数据库方向）
   文件用途 : 触发器与存储过程 —— 数据库端业务规则的核心落地
   执行顺序 : 第 5 个执行（依赖 02 的表结构）
   设计说明 :
     1. 本脚本对应任务书复杂性要求："业务约束与事务""触发器或存储过程"；
     2. 三大事务入口（均为显式事务 + 行锁，详见事务并发设计说明文档）：
          sp_enroll        选课：学籍校验/重复校验/先修校验/学分上限/容量扣减
          sp_drop_course   退选：仅未出分可退，释放名额
          sp_input_grade   成绩录入：状态与范围校验 + 事务提交
     3. 触发器分两类：
          - 维护型：t_enrollment 的 AFTER INSERT / AFTER DELETE 自动维护
            enrolled_count，保证"账面人数 = 实际记录数"永远一致；
          - 兜底型：绕过存储过程直接写库时，仍能拦截超容量与非法成绩。
     4. 错误处理约定：存储过程用 SIGNAL SQLSTATE '45000' 抛业务错误，
        错误消息以 [错误码] 开头，应用层据此向用户展示友好提示。
     5. 字符集与排序规则：参数与局部变量显式声明 utf8mb4_unicode_ci，与表一致，
        避免 MySQL 8 下 "Illegal mix of collations" 导致过程调用失败。
     6. 并发要点：
          - sp_enroll 事务内先锁定学生行（FOR UPDATE），串行化同一学生的并发选课，
            保证重复选课校验与 25 学分上限校验不会被并发绕过；
          - 再锁定教学班行（FOR UPDATE），串行化同一教学班的容量判断，防止超卖。
   ============================================================================ */

USE student_course_db;

DELIMITER $$   -- 以下过程体内部含分号，临时改用 $$ 作为语句结束符

-- ============================================================================
-- 触发器 1：选课后自动 +1 已选人数
--   触发时机：t_enrollment AFTER INSERT
--   作用：保证 enrolled_count 与实际选课记录数一致（账实一致）。
-- ============================================================================
DROP TRIGGER IF EXISTS tr_enroll_after_insert$$
CREATE TRIGGER tr_enroll_after_insert
AFTER INSERT ON t_enrollment
FOR EACH ROW
BEGIN
    UPDATE t_course_offering
       SET enrolled_count = enrolled_count + 1
     WHERE offering_id = NEW.offering_id;
END$$

-- ============================================================================
-- 触发器 2：退选后自动 -1 已选人数（释放名额）
--   触发时机：t_enrollment AFTER DELETE
--   注：t_enrollment 外键为 ON DELETE RESTRICT，删除学生/教学班不会级联
--       绕过本触发器，已选人数不会因级联删除而账实不符。
-- ============================================================================
DROP TRIGGER IF EXISTS tr_enroll_after_delete$$
CREATE TRIGGER tr_enroll_after_delete
AFTER DELETE ON t_enrollment
FOR EACH ROW
BEGIN
    UPDATE t_course_offering
       SET enrolled_count = enrolled_count - 1
     WHERE offering_id = OLD.offering_id;
END$$

-- ============================================================================
-- 触发器 3：成绩录入/修改后校验兜底
--   触发时机：t_enrollment BEFORE UPDATE
--   作用：即使绕过 sp_input_grade 直接 UPDATE 成绩，也拦截越界值。
--         （CHECK 约束已兜底一次，触发器给出更友好的错误文案）
-- ============================================================================
DROP TRIGGER IF EXISTS tr_enroll_before_update$$
CREATE TRIGGER tr_enroll_before_update
BEFORE UPDATE ON t_enrollment
FOR EACH ROW
BEGIN
    IF NEW.grade IS NOT NULL AND (NEW.grade < 0 OR NEW.grade > 100) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '[E401] 成绩必须在 0~100 之间';
    END IF;
END$$

-- ============================================================================
-- 触发器 4：超容量兜底拦截
--   触发时机：t_course_offering BEFORE UPDATE
--   作用：若有人绕过 sp_enroll 手工把 enrolled_count 改到超过 capacity，
--         或缩小 capacity 到低于已选人数，直接拒绝写入。
-- ============================================================================
DROP TRIGGER IF EXISTS tr_offering_quota_check$$
CREATE TRIGGER tr_offering_quota_check
BEFORE UPDATE ON t_course_offering
FOR EACH ROW
BEGIN
    IF NEW.enrolled_count > NEW.capacity THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '[E402] 已选人数不允许超过课程容量';
    END IF;
END$$

-- ============================================================================
-- 存储过程 1：sp_enroll —— 学生选课（核心事务）
-- 入参：p_student_id  学号（11 位）
--       p_offering_id 教学班编号
-- 返回：成功 COMMIT；失败 ROLLBACK 并 SIGNAL 抛出业务错误
-- 校验流水（按开销从小到大排序，尽早失败）：
--   ① 学籍状态必须是"在读"（同时锁定学生行，串行化同一学生的并发选课）；
--   ② 教学班必须存在；
--   ③ 同一学期不能重复选同一门课程（含该课程的不同教学班）；
--   ④ 先修课校验：该课程全部先修课都须已有成绩且 ≥ 60 分；
--   ⑤ 学分上限：当前学期已选学分 + 本课学分 ≤ 25；
--   ⑥ 容量校验：SELECT ... FOR UPDATE 锁定教学班行，防止并发超卖。
-- 并发设计要点：
--   ① 的学生行锁让同一学生的并发请求排队，③⑤ 读到的是最新已提交数据；
--   ⑥ 的教学班行锁让抢最后一个名额的事务排队，后到者读到
--   enrolled_count = capacity，从而正确拒绝，绝不多卖一个名额。
-- ============================================================================
DROP PROCEDURE IF EXISTS sp_enroll$$
CREATE PROCEDURE sp_enroll(
    IN p_student_id  CHAR(11) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
    IN p_offering_id INT)
BEGIN
    DECLARE v_status     VARCHAR(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; -- 学生学籍状态
    DECLARE v_term       CHAR(6)     CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; -- 教学班开课学期
    DECLARE v_course_id  CHAR(8)     CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; -- 教学班对应课程编号
    DECLARE v_credit     TINYINT UNSIGNED;      -- 本课学分
    DECLARE v_enrolled   SMALLINT UNSIGNED;     -- 已选人数（锁行后读取）
    DECLARE v_capacity   SMALLINT UNSIGNED;     -- 容量
    DECLARE v_done_cnt   INT;                   -- 未通过的先修课数量
    DECLARE v_earned     INT UNSIGNED DEFAULT 0; -- 本学期已选学分

    DECLARE EXIT HANDLER FOR SQLEXCEPTION   -- 任何异常统一回滚，保证原子性
    BEGIN
        ROLLBACK;
        RESIGNAL;                            -- 把原始错误（含自定义 SIGNAL）继续抛给应用层
    END;

    START TRANSACTION;                       -- ===== 事务开始 =====

    -- ① 学籍校验 + 学生行锁：只有"在读"学生可以选课；
    --    FOR UPDATE 锁定该学生行，使同一学生的并发选课请求串行执行，
    --    保证后续重复选课校验与学分上限校验读取到最新已提交数据。
    SELECT s_status INTO v_status
      FROM t_student
     WHERE student_id = p_student_id
       FOR UPDATE;
    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '[E101] 学号不存在';
    ELSEIF v_status <> '在读' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '[E102] 非在读学生不允许选课';
    END IF;

    -- ② 教学班存在性校验（顺带取后续要用的字段）
    SELECT off.term, off.course_id, co.credit
      INTO v_term, v_course_id, v_credit
      FROM t_course_offering off
      JOIN t_course co ON co.course_id = off.course_id
     WHERE off.offering_id = p_offering_id;
    IF v_term IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '[E103] 教学班不存在';
    END IF;

    -- ③ 重复选课校验：同一学期不能重复选同一门课程（含不同教学班）
    --    配合 uq_enrollment 唯一索引（同一教学班）双保险
    IF EXISTS (SELECT 1
                 FROM t_enrollment e
                 JOIN t_course_offering o ON o.offering_id = e.offering_id
                WHERE e.student_id = p_student_id
                  AND o.course_id  = v_course_id
                  AND o.term       = v_term) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '[E104] 同一学期不能重复选修同一门课程';
    END IF;

    -- ④ 先修课校验：统计"没有通过"的先修课数量
    --    判定通过标准：已有成绩 且 grade >= 60 且 成绩状态不是缓考
    SELECT COUNT(*) INTO v_done_cnt
      FROM t_prerequisite pre
     WHERE pre.course_id = v_course_id
       AND NOT EXISTS (
            SELECT 1 FROM t_enrollment e
              JOIN t_course_offering off2 ON off2.offering_id = e.offering_id
             WHERE e.student_id = p_student_id
               AND off2.course_id = pre.prereq_course_id
               AND e.grade IS NOT NULL
               AND e.grade >= 60
               AND e.grade_status <> '缓考' );
    IF v_done_cnt > 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '[E105] 存在未通过的先修课程，不允许选修';
    END IF;

    -- ⑤ 学分上限校验：本学期已选学分（含未出分的在读课程）+ 本课 ≤ 25
    SELECT IFNULL(SUM(co.credit), 0) INTO v_earned
      FROM t_enrollment e
      JOIN t_course_offering off2 ON off2.offering_id = e.offering_id
      JOIN t_course co ON co.course_id = off2.course_id
     WHERE e.student_id = p_student_id
       AND off2.term = v_term;
    IF v_earned + v_credit > 25 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '[E106] 超出每学期 25 学分的选课上限';
    END IF;

    -- ⑥ 容量校验（并发安全）：FOR UPDATE 锁定教学班行
    SELECT enrolled_count, capacity INTO v_enrolled, v_capacity
      FROM t_course_offering
     WHERE offering_id = p_offering_id
       FOR UPDATE;
    IF v_enrolled >= v_capacity THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '[E107] 课程容量已满';
    END IF;

    -- 全部校验通过：写入选课记录
    -- （enrolled_count 由 AFTER INSERT 触发器自动 +1，这里不再手工改，
    --   避免"过程 + 触发器"双重维护造成 +2 错误）
    INSERT INTO t_enrollment (offering_id, student_id)
    VALUES (p_offering_id, p_student_id);

    COMMIT;                                   -- ===== 事务提交 =====
END$$

-- ============================================================================
-- 存储过程 2：sp_drop_course —— 学生退选（释放名额）
-- 入参：p_student_id  学号
--       p_offering_id 教学班编号
-- 业务规则：成绩已录入（grade 非空）的课程不允许退选；
--           退选 = 删除选课记录，名额由 AFTER DELETE 触发器自动释放。
-- ============================================================================
DROP PROCEDURE IF EXISTS sp_drop_course$$
CREATE PROCEDURE sp_drop_course(
    IN p_student_id  CHAR(11) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
    IN p_offering_id INT)
BEGIN
    DECLARE v_grade DECIMAL(5,1);
    DECLARE v_cnt INT;                        -- 选课记录是否存在（0=不存在）

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;                        -- ===== 事务开始 =====

    -- 锁定选课记录并读取成绩，防止"教师录成绩"与"学生退选"并发竞争
    -- 注意：必须同时读"是否存在"和"是否已出分"两个字段，
    --       否则 grade 为 NULL 时无法区分"没选课"和"还没出分"两种情况
    SELECT COUNT(*), MAX(grade) INTO v_cnt, v_grade
      FROM t_enrollment
     WHERE student_id = p_student_id AND offering_id = p_offering_id
       FOR UPDATE;
    IF v_cnt = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '[E201] 选课记录不存在';
    ELSEIF v_grade IS NOT NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '[E202] 成绩已录入的课程不允许退选';
    END IF;

    DELETE FROM t_enrollment
     WHERE student_id = p_student_id AND offering_id = p_offering_id;

    COMMIT;                                   -- ===== 事务提交 =====
END$$

-- ============================================================================
-- 存储过程 3：sp_input_grade —— 教师录入成绩（事务）
-- 入参：p_offering_id 教学班编号
--       p_student_id  学号
--       p_grade       成绩（0~100，可为 NULL，具体按状态处理）
--       p_status      成绩状态（'正常'/'缺考'/'缓考'）
-- 业务规则：
--   - 正常：必须给出 0~100 的成绩（NULL 或越界报 E301）；
--   - 缺考：强制按 0 分写入，p_grade 可传 NULL；
--   - 缓考：成绩暂记为 NULL，成绩状态记'缓考'，不计入统计与预警；
--   - 选课记录不存在报 E302（先判存在性，不用 ROW_COUNT() 判断，
--     因为重复录入相同成绩时 UPDATE 影响行数为 0 但记录实际存在）；
--   - 非法成绩状态报 E303。
-- ============================================================================
DROP PROCEDURE IF EXISTS sp_input_grade$$
CREATE PROCEDURE sp_input_grade(
    IN p_offering_id INT,
    IN p_student_id  CHAR(11) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
    IN p_grade       DECIMAL(5,1),
    IN p_status      VARCHAR(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci)
BEGIN
    DECLARE v_grade DECIMAL(5,1);   -- 最终写入的成绩
    DECLARE v_cnt   INT;            -- 选课记录是否存在

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    -- 入参校验①：成绩状态必须合法
    IF p_status IS NULL OR p_status NOT IN ('正常','缺考','缓考') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '[E303] 成绩状态只能是 正常/缺考/缓考';
    END IF;

    -- 入参校验②：按成绩状态确定最终成绩
    IF p_status = '缺考' THEN
        SET v_grade = 0.0;                       -- 缺考按 0 分计
    ELSEIF p_status = '缓考' THEN
        SET v_grade = NULL;                      -- 缓考暂不出分
    ELSE
        IF p_grade IS NULL OR p_grade < 0 OR p_grade > 100 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '[E301] 成绩必须在 0~100 之间';
        END IF;
        SET v_grade = p_grade;
    END IF;

    START TRANSACTION;                        -- ===== 事务开始 =====

    -- 先锁定并确认选课记录存在（避免 ROW_COUNT()=0 误判）
    SELECT COUNT(*) INTO v_cnt
      FROM t_enrollment
     WHERE offering_id = p_offering_id
       AND student_id  = p_student_id
       FOR UPDATE;
    IF v_cnt = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '[E302] 选课记录不存在，无法录入成绩';
    END IF;

    UPDATE t_enrollment
       SET grade        = v_grade,
           grade_status = p_status
     WHERE offering_id = p_offering_id
       AND student_id  = p_student_id;

    COMMIT;                                   -- ===== 事务提交 =====
END$$

DELIMITER ;   -- 恢复默认语句结束符

SELECT '05_triggers_procedures.sql 执行完成：4 个触发器 + 3 个存储过程已创建' AS 执行结果;