# 学生学业与选课管理系统

> 数据库原理课程设计（2026 版）· 课题四 · 软件工程专业

基于 **MySQL 8.0 + FastAPI + 原生 HTML/CSS/JavaScript** 的学生学业与选课管理系统，覆盖管理员、教师、学生三类角色，包含选课事务、并发容量控制、成绩与排名、学业预警、CSV 导出等完整业务流程。

## 成员与分工

| 成员 | 分工 | Git 提交 |
|---|---|---|
| 甲（ylzh14） | 数据库设计与脚本（DDL、约束、索引、视图、触发器/存储过程、权限、备份恢复）+ 后端分层实现 | `feat(db)` / `feat(backend)` 等 |
| 丙（Liushuoyu-SE） | 前端页面与交互、系统测试与测试素材、Git 仓库维护、演示材料 | `feat(web)` / `test` / `test(system)` 等 |
| 乙（Liuyuhao-hub123） | 设计报告、测试报告汇总、AI 记录汇总、排版打包与答辩材料 | `docs` 提交报告于 `05-报告与答辩` |

## 目录结构

```text
├─ 01-数据库脚本/        # 01~07 按序执行；08 为备份恢复方案
├─ 02-源代码/
│  ├─ backend/          # FastAPI 分层：api / services / repositories
│  ├─ frontend/         # 原生单页应用（无外部 CDN）
│  ├─ tests/            # 33 个 pytest 集成测试
│  ├─ scripts/          # 应用账号、演示密码脚本
│  └─ README.md         # 架构、接口、启动与 FAQ 详解
├─ 03-过程素材/
│  ├─ 甲-数据库/        # ER 图、3NF、数据字典、数据库测试记录
│  └─ 丙-系统/          # 测试记录、21 张截图、Postman 集合、缺陷记录、部署与演示文档
├─ 04-AI使用记录/       # 甲、丙 AI 使用记录表
├─ 05-报告与答辩/       # 乙汇总的报告与答辩材料
├─ 一键初始化数据库.ps1  # Windows：建库 + 账号 + 演示密码 + pytest
├─ 启动系统.ps1          # Windows：启动服务
└─ 运行教程.md           # 详细图文步骤
```

## 快速开始（Windows）

前置：MySQL 8.0 服务运行中；Python 3.12（依赖已安装在 `02-源代码/.venv`）。

```powershell
# 1. 初始化数据库（按提示输入 root 密码，自动执行 01~07、应用账号、演示密码与测试）
powershell -ExecutionPolicy Bypass -File .\一键初始化数据库.ps1

# 2. 启动系统
.\启动系统.ps1
```

浏览器访问 <http://127.0.0.1:8000>。

演示账号（统一密码 `Demo@1234`）：

| 角色 | 账号 |
|---|---|
| 管理员 | `admin` |
| 教师 | `T0000001` / `T0000002` |
| 学生（孙磊） | `20241104005` |
| 预警演示（王五） | `20241104003` |

## 测试

```powershell
cd 02-源代码
.\.venv\Scripts\python.exe -m pytest -q
```

- 自动化测试：**33 passed**（认证权限、CRUD、选课规则 E102~E107、并发抢容量、成绩/排名/预警/导出）
- 接口集合：Postman 61 个请求；界面测试：21 个场景截图，详见 `03-过程素材/丙-系统/`

## Git 提交证据

仓库地址：<https://github.com/liushuoyu-SE/Lsy-ass-db> ｜ [在线提交记录](../../commits/main)

全组提交历史（甲 `ylzh14` 负责数据库与后端，丙 `Liushuoyu-SE` 负责前端、测试与工程化，乙 `Liuyuhao-hub123` 负责报告与答辩材料）：

![全组 Git 提交记录](07-版本控制记录/Git提交记录-全组.png)

丙（Liushuoyu-SE）个人提交明细：

![丙 Git 提交记录](03-过程素材/丙-系统/Git提交记录-丙.png)

提交明细文本另见 `03-过程素材/丙-系统/Git提交记录-丙.txt`。

## 说明

- 应用使用最小权限账号 `app_service`（仅 DML 与存储过程 EXECUTE，无 DDL）。
- 选课容量与学分上限通过数据库行锁 + 存储过程保证并发一致性。
- 提交信息采用 Conventional Commits 规范，完整过程见本仓库 [Commits](../../commits/main)。
