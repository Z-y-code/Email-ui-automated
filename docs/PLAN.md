# 企业级 Web UI 自动化测试平台 — 项目开发计划（Plan Document）

> 项目名称：Email-ui-automated（企业级 Web UI 自动化测试平台）  
> 技术栈：Python 3.10+ / Playwright / pytest / Allure / yaml / loguru  
> 文档版本：v2.0  
> 更新时间：2026-11-25  
> 状态标记：⬜ 未开始 ｜ 🔄 进行中 ｜ ✅ 已完成 ｜ ⏸️ 暂停

---

## 1. 项目背景

企业级 Web 应用随着业务规模扩大，前端 UI 迭代频繁、回归成本持续上升。当前依赖手工回归测试存在以下痛点：

- **回归效率低**：核心流程每次发版需人工重复验证，耗时且易遗漏；
- **缺乏基础设施**：无统一自动化框架，历史脚本散落、可维护性差；
- **环境混乱**：dev/test/staging/prod 多环境无统一切换机制，配置散落各处；
- **账号治理缺失**：测试账号靠口头/文档传递，无集中式管理；
- **反馈滞后**：测试结果依赖人工查看，无自动报告与告警通知；
- **不可持续**：无 CI/CD 集成，自动化无法纳入研发流程闭环。

因此需要构建一套**长期维护、高扩展性、生产级**的 Web UI 自动化测试基础设施，而非一次性脚本。

---

## 2. 项目目标

### 2.1 核心目标
1. 构建基于 Python + Playwright + pytest 的企业级 UI 自动化测试框架；
2. 支持 **多环境**（dev / test / staging / prod）一键切换运行；
3. 支持 **多账号** 体系，集中管理、自动切换、参数化执行；
4. 全面采用 **POM（Page Object Model）** 架构，测试代码只描述业务；
5. 失败自动取证：**截图 + 页面源码 + Playwright Trace**；
6. 自动生成 **Allure 报告**（步骤 / 附件 / 环境信息 / 执行时间）；
7. 执行结束自动发送 **飞书通知**，失败自动 @ 负责人；
8. 支持 **Jenkins / GitHub Actions / 定时任务** 调度。

### 2.2 非目标（本期不做）
- 不实现 Web 管理平台（仅 CLI + CI 集成）；
- 不做移动端 / 桌面端自动化；
- 不做性能测试。

---

## 3. 技术选型

| 类别 | 选型 | 说明 |
|---|---|---|
| 开发语言 | Python 3.10+ | 类型注解 + 模块化 |
| UI 自动化 | Playwright | Chromium / Firefox / Webkit 三引擎 |
| 测试框架 | pytest | fixture 体系 + 标记 + 插件生态 |
| 报告 | Allure Report | allure-pytest + allure CLI |
| 配置 | yaml + PyYAML | 多环境配置文件 |
| 日志 | loguru | 按天滚动、保留策略、线程安全 |
| 并行 | pytest-xdist | 多进程并行（可选） |
| 防 flaky | pytest-rerunfailures | 失败重试（可配置） |
| 超时控制 | pytest-timeout | 用例级超时兜底 |
| 通知 | requests + 飞书 Webhook | 富文本卡片 + @ 负责人 |
| 调度 | Jenkins / GitHub Actions / cron | CI/CD 集成 |
| 依赖管理 | requirements.txt | 版本锁定 |

---

## 4. 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                        CI/CD 调度层                          │
│          Jenkins / GitHub Actions / 定时任务(cron)            │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                        pytest 执行层                         │
│   conftest.py（fixture工厂）→ 测试用例 → 断言                 │
│   （根级 conftest + tests/conftest 双层）                     │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                      POM 页面对象层                          │
│   LoginPage / HomePage / ...（仅描述业务，不接触元素）        │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                      Core 核心层                            │
│  ConfigManager │ AccountManager │ BrowserManager            │
│  BasePage │ ScreenshotManager │ ReportManager │ Logger      │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                      基础设施层                              │
│  utils（yaml/path/time）│ Playwright │ loguru │ Allure      │
└──────────────────────────┬──────────────────────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                      输出/反馈层                             │
│  Allure报告 │ logs │ 截图 │ Trace │ 飞书通知                 │
└─────────────────────────────────────────────────────────────┘
```

**依赖原则**：测试 → POM → Core → 基础设施，单向依赖、分层解耦。

---

## 5. 模块拆分

### 5.1 目录结构

```
ui-auto-platform/
├── config/                  # 多环境配置（dev/test/staging/prod 四套 yaml）
├── core/                    # ★核心模块层
│   ├── config_manager.py    #   ConfigManager：环境配置加载/合并/覆盖/单例
│   ├── account_manager.py   #   AccountManager：多账号读取/参数化/脱敏
│   ├── browser_manager.py   #   BrowserManager：浏览器生命周期/多引擎/Context
│   ├── base_page.py         #   BasePage：页面基础操作封装
│   ├── screenshot_manager.py#   ScreenshotManager：截图/HTML/Trace 三类证据
│   ├── report_manager.py    #   ReportManager：Allure 环境信息/报告生成
│   └── logger.py            #   全局日志系统（loguru）
├── pages/                   # POM 页面对象层（login_page.py / home_page.py ...）
├── tests/                   # 测试用例层（test_login.py ...）+ tests/conftest.py
├── data/                    # 测试数据（accounts.yaml 账号 + test_data/ 用例数据）
├── utils/                   # 通用工具（yaml_utils / path_utils / time_utils）
├── notification/            # 飞书通知层（feishu_notifier.py + templates/）
├── scripts/                 # 运维脚本（run_tests.py / generate_report.py ...）
├── reports/                 # Allure 结果与报告（运行时生成）
├── screenshots/             # 失败截图/页面源码/trace（运行时生成）
├── logs/                    # loguru 日志（运行时生成）
├── conftest.py              # 根级 fixture：env 参数/浏览器/失败处理
├── pytest.ini              # pytest 全局配置
├── requirements.txt        # 依赖清单
├── .gitignore
├── .github/workflows/      # GitHub Actions CI 流水线
└── README.md               # 使用文档
```

### 5.2 核心模块职责

| 模块 | 职责 | 关键设计 |
|---|---|---|
| ConfigManager | 环境配置加载 | 命令行 > 环境变量 > YAML；dataclass 类型暴露；单例 |
| AccountManager | 账号管理 | 按环境取号/默认回退/环境变量覆盖；密码脱敏；@pytest.mark.accounts 自动参数化 |
| BrowserManager | 浏览器生命周期 | 三引擎切换；headless 开关；viewport/proxy/download/trace；每测试独立 Context |
| BasePage | 页面基础操作 | click/fill/wait/upload/download/screenshot 等；data-testid 优先；操作日志 |
| ScreenshotManager | 失败取证 | PNG 截图 + HTML 源码 + trace.zip 三类证据；按时间戳归档；attach 到 Allure |
| ReportManager | Allure 管理 | 环境信息注入；旧结果清理；报告生成封装 |
| FeishuNotifier | 通知发送 | 富文本卡片；失败 @ 负责人；3 次重试；失败不阻塞主流程 |

### 5.3 BasePage API 清单

```
click / fill / input_text / get_text / get_attribute / wait_visible
wait_hidden / wait_clickable / upload_file / download_file / screenshot
scroll / select_option / switch_iframe / switch_window / open_url
```

---

## 6. 开发阶段规划（8 个 Phase）

| Phase | 名称 | 核心产出 | 状态 |
|---|---|---|---|
| Phase 1 | 项目初始化 | 依赖/配置/数据/目录骨架 | ✅ |
| Phase 2 | 核心框架 | utils + Config + Account + Logger | ✅ |
| Phase 3 | Playwright 封装 | BrowserManager + BasePage + ScreenshotManager | ✅ |
| Phase 4 | POM 页面体系 | LoginPage + HomePage + 定位器管理 | ✅ |
| Phase 5 | 测试执行体系 | 根/tests conftest + 登录用例 + 失败取证 | 🔄 |
| Phase 6 | 报告系统 | ReportManager + Allure 集成 + 生成脚本 | ✅ |
| Phase 7 | 通知系统 | FeishuNotifier + 结果统计 + 集成 | ✅ 本地验收通过 |
| Phase 8 | CI/CD | 一键脚本 + GitHub Actions + Jenkins + README | 🔄 本地验收通过，远程 CI 待验收 |

依赖关系：Phase 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8，除 6/7 可并行外均串行推进。

---

## 7. 每阶段任务列表

### Phase 1：项目初始化 ✅

> 目标：搭建可运行的项目骨架与配置模板。

| # | 任务 | 状态 |
|---|---|---|
| 1.1 | 创建 requirements.txt（依赖版本锁定） | ✅ |
| 1.2 | 创建 pytest.ini（标记/超时/报告路径） | ✅ |
| 1.3 | 创建 config/ 四套环境配置（dev/test/staging/prod） | ✅ |
| 1.4 | 创建 data/accounts.yaml 多账号模板 + test_data/ 目录 | ✅ |
| 1.5 | 创建 .gitignore 与运行目录（reports/screenshots/logs） | ✅ |
| 1.6 | 创建 core/pages/tests/utils/notification/scripts 包骨架 | ✅ |

---

### Phase 2：核心框架

> 目标：实现配置、账号、日志等无浏览器依赖的核心能力。

| # | 任务 | 状态 |
|---|---|---|
| 2.1 | utils：yaml_utils（安全加载/深合并/环境变量占位符） | ✅ |
| 2.2 | utils：path_utils（路径常量/目录自动创建） | ✅ |
| 2.3 | utils：time_utils（时间格式化/文件命名） | ✅ |
| 2.4 | core/logger.py：loguru 全局日志（按天滚动/保留/线程安全） | ✅ |
| 2.5 | core/config_manager.py：ConfigManager（环境解析/合并/单例/环境变量覆盖） | ✅ |
| 2.6 | core/account_manager.py：AccountManager（取号/脱敏/参数化钩子） | ✅ 已落盘；根级 conftest 已接入参数化 |
| 2.7 | 核心模块单元验证（纯函数级，不依赖浏览器） | ✅ 29/29 通过（2026-11-24） |

---

### Phase 3：Playwright 封装

> 目标：封装浏览器生命周期与页面基础操作。

| # | 任务 | 状态 |
|---|---|---|
| 3.1 | core/browser_manager.py：BrowserManager（launch/context/page/close/trace） | ✅ |
| 3.2 | core/base_page.py：BasePage（全部基础操作 API + 日志 + data-testid 策略） | ✅ |
| 3.3 | core/screenshot_manager.py：ScreenshotManager（PNG/HTML/Trace 三类证据） | ✅ |
| 3.4 | BrowserManager 与 ScreenshotManager 冒烟验证 | ✅ |

---

### Phase 4：POM 页面体系

> 目标：基于 BasePage 实现首个业务页面（登录页）。

| # | 任务 | 状态 |
|---|---|---|
| 4.1 | pages/login_page.py：LoginPage（input_username/input_password/click_login/login） | ✅ |
| 4.2 | pages/home_page.py：HomePage（登出验证/欢迎信息） | ✅ |
| 4.3 | 页面定位器集中管理（data-testid 优先策略） | ✅ |

---

### Phase 5：测试执行体系

> 目标：编写登录测试，覆盖多账号参数化与失败取证链路。

| # | 任务 | 状态 |
|---|---|---|
| 5.1 | 根级 conftest.py（--env/--browser/--headed 参数 + session fixture） | ✅ 已实现，待实际用例验证 |
| 5.2 | tests/conftest.py（账号 fixture / 页面 fixture / 失败钩子） | ✅ 已实现，本地 Chromium 运行验证通过（2026-11-24） |
| 5.3 | tests/test_login.py：成功登录（@pytest.mark.accounts 多账号）+ 失败场景 | 🔄 已实现，本地模拟调试 6/6 通过；真实站点验收待完成 |
| 5.4 | 失败截图/HTML/Trace 链路验证 | ✅ 复用登录用例，本地故障注入、取证与资源释放验收通过；真实站点待验收 |

---

### Phase 6：报告系统

> 目标：完整 Allure 报告（步骤/截图/日志/环境信息/执行时间）。

| # | 任务 | 状态 |
|---|---|---|
| 6.1 | Allure 装饰器封装（step/title/description） | ✅ 静态步骤和元数据已接入登录用例 |
| 6.2 | 截图/HTML 附件挂载到 Allure | ✅ PNG/HTML/Trace/错误日志附件已验证 |
| 6.3 | core/report_manager.py：environment.properties 注入 + 结果清理 | ✅ 环境信息与旧结果归档已验证 |
| 6.4 | scripts/generate_report.py：报告生成/清理/打开 | ✅ 生成与归档 CLI、HTML 渲染已验证；--open 启动服务为显式选项 |

---

### Phase 7：通知系统

> 目标：测试结束后自动发送结果消息并 @ 失败负责人。

| # | 任务 | 状态 |
|---|---|---|
| 7.1 | notification/templates/：富文本卡片消息模板 | ✅ 成功/失败统计卡片及负责人提及已验证 |
| 7.2 | notification/feishu_notifier.py：FeishuNotifier（webhook/重试/超时） | ✅ 本地 HTTP、业务拒绝、超时及有界重试验证通过 |
| 7.3 | Allure 结果解析 → 统计 pass/fail/rate + 失败人提取 | ✅ 当前运行隔离、重试去重、owner 提取与降级已验证 |
| 7.4 | 集成到测试收尾流程（pytest_sessionfinish） | ✅ 控制进程发送；通知失败不改变测试退出码 |

---

### Phase 8：CI/CD

> 目标：一键编排 + 流水线 + 定时执行 + 完整文档。

| # | 任务 | 状态 |
|---|---|---|
| 8.1 | scripts/run_tests.py：一键编排（pytest→Allure→飞书） | ✅ 6 个本地编排场景验收通过 |
| 8.2 | .github/workflows/：GitHub Actions（含定时 cron） | 🔄 已提供，actionlint 通过，待托管 runner 执行 |
| 8.3 | Jenkinsfile（可选） | 🔄 示例已提供，待 Jenkins 服务端验收 |
| 8.4 | README.md：运行命令/配置说明/扩展指南 | ✅ 已完成 |

---

## 8. 每阶段输入输出

| Phase | 输入（前置依赖） | 输出（交付物） | 完成标志 |
|---|---|---|---|
| **Phase 1** | 无（全新仓库） | 依赖清单、配置模板、数据模板、目录骨架 | 依赖可安装、配置可解析 |
| **Phase 2** | Phase 1 | utils 三件套、ConfigManager、AccountManager、logger | ConfigManager 可加载四套环境；Account 可读取/脱敏 |
| **Phase 3** | Phase 2 | BrowserManager、BasePage、ScreenshotManager | 可启动浏览器、执行基础操作、失败三类取证 |
| **Phase 4** | Phase 3 | LoginPage、HomePage | 登录页面对象可完成业务流程调用 |
| **Phase 5** | Phase 4 | 根/tests conftest、test_login | `pytest --env=test` 跑通登录用例，失败自动取证 |
| **Phase 6** | Phase 5 | ReportManager、Allure 集成、生成脚本 | Allure 报告含步骤/截图/日志/环境信息 |
| **Phase 7** | Phase 5 | FeishuNotifier、消息模板、结果统计 | 执行结束收到飞书卡片，失败 @ 负责人 |
| **Phase 8** | 全部 | run_tests.py、流水线、README | CI 一键执行 + 报告 + 通知全链路 |

---

## 9. 验收标准

### 9.1 功能验收
1. `pytest --env=test` 可在本地完整跑通登录用例（多账号参数化）；
2. `pytest --env=dev --headed --browser=firefox` 支持环境/浏览器/有头模式切换；
3. 失败用例自动保存 **截图 + HTML + Trace**，并挂载到 Allure；
4. Allure 报告包含：测试步骤、截图附件、错误日志、执行时间、环境信息；
5. 执行结束后飞书收到测试结果卡片，失败用例自动 @ 负责人；
6. GitHub Actions 可定时（如每天凌晨 2 点）执行回归并发布报告。

### 9.2 工程质量验收
1. 全部代码符合 PEP8 + 类型注解 + 模块化；
2. POM 架构：测试代码 0 直接元素操作；
3. 密码/Webhook 等敏感信息不入库，支持环境变量注入；
4. 异常处理完整，失败降级不阻塞主流程；
5. 日志按天滚动，截图/报告按时间戳归档不覆盖。

---

## 10. 风险点

| # | 风险 | 影响 | 应对措施 |
|---|---|---|---|
| 1 | 测试环境不稳定导致用例 flaky | 误报、CI 失败率上升 | 显式等待策略 + pytest-rerunfailures 重试 + 结果趋势监控 |
| 2 | 元素定位随 UI 改版失效 | 用例维护成本高 | data-testid 优先 + 定位器集中管理 + 页面对象隔离 |
| 3 | 多环境配置漂移（各环境行为不一致） | 用例在部分环境失败 | 统一配置模板 + 按环境账号隔离 + 环境差异文档化 |
| 4 | 并行执行资源竞争（xdist） | 相互依赖用例冲突 | 每测试独立 Context + 数据隔离 + 用例间无状态约束 |
| 5 | 账号/Webhook 敏感信息泄露 | 安全事件 | 密码脱敏 + .gitignore + 环境变量/CI Secret 注入 |
| 6 | 浏览器崩溃/僵尸进程 | 资源泄漏、CI 挂起 | BrowserManager 统一生命周期 + try/finally 兜底清理 + pytest-timeout 兜底 |
| 7 | 业务页面未知（尚未提供真实被测系统） | 用例无法落地验证 | 登录场景作为通用样例（可替换），真实页面后续按 POM 模板扩展 |
| 8 | 通知失败影响 CI 结果 | 误报构建失败 | 通知 catch-all 降级，不改变 pytest 退出码 |

---

## 11. 后续扩展计划

| # | 扩展方向 | 说明 | 优先级 |
|---|---|---|---|
| 1 | 更多业务页面 | 按 POM 模板扩展（用户管理/订单/报表等） | 高 |
| 2 | API 接口自动化 | 复用 ConfigManager/AccountManager，引入 requests 层 | 中 |
| 3 | 测试数据工厂 | 前后置数据构造/清理（数据库/接口造数） | 中 |
| 4 | 可视化平台 | Web 管理界面：用例管理/执行记录/报告预览 | 低 |
| 5 | 多项目支持 | 配置空间隔离，支持多个被测项目共用框架 | 中 |
| 6 | 结果趋势分析 | 采集历史执行数据，生成质量趋势图表 | 中 |
| 7 | 消息多渠道 | 支持钉钉/企业微信/Slack 通知 | 低 |
| 8 | 智能等待增强 | 接入视觉比对/OCR 断言（复杂场景） | 低 |

---

## 附：运行命令（规划）

```bash
# 安装依赖
pip install -r requirements.txt
playwright install chromium

# 本地运行（测试环境）
pytest --env=test

# 指定浏览器 / 有头模式
pytest --env=test --browser=firefox --headed

# 执行时归档旧结果
pytest --env=test --clean-results

# 生成/打开报告（自动查找系统或 .tools 内的 CLI/Java）
python scripts/generate_report.py --clean
python scripts/generate_report.py --open

# 本地 Allure 完整验证（含故意失败）
python scripts/verify_phase6.py

# 一键编排（测试+报告+通知）
python scripts/run_tests.py --env=test --notify
```

---

## 当前进度快照（2026-11-25）

> 本次依据实际文件、环境修复及本地冒烟结果核对。代码已实现不等于业务验收通过；已重新运行本地 HTML 冒烟，尚未运行真实站点测试。

| Phase | 状态 | 说明 |
|---|---|---|
| Phase 1 项目初始化 | ✅ 基本完成 | 依赖、四套环境配置、账号数据与目录骨架齐全 |
| Phase 2 核心框架 | ✅ 已完成 | utils、ConfigManager、Logger、AccountManager 已实现；独立单元验证 29/29 通过 |
| Phase 3 Playwright 封装 | ✅ 已实现，有历史验证记录 | BrowserManager、BasePage、ScreenshotManager 齐全；2026-09-29 日志记录浏览器、页面操作及 PNG/HTML/Trace 取证 |
| Phase 4 POM 页面体系 | ✅ 代码完成，业务验收待补 | LoginPage、HomePage、集中定位器已实现；定位器仍为通用约定，需对齐真实系统 |
| Phase 5 测试执行体系 | 🔄 真实站点验收待补 | 根级 pytest 入口及 tests/conftest.py 已实现；5.2/5.4 本地验收通过；5.3 登录用例本地模拟 6/6 通过，真实站点验收待完成 |
| Phase 6 报告系统 | ✅ 本地验收完成 | 步骤、附件、环境信息、归档、HTML 生成及浏览器渲染通过 |
| Phase 7 通知系统 | ✅ 本地验收完成 | 卡片/统计/重试/超时/收尾集成通过；真实飞书投递待验收 |
| Phase 8 CI/CD | 🔄 本地完成，远程待验收 | 一键编排、GitHub workflow、Jenkins 示例、README 已实现；75 个单元测试与 6 个编排场景通过 |

### 当前验证与限制

- 用户要求再次尝试（2026-11-25，约 13:59）：重新读取当前 tester 配置并使用全新浏览器会话，密码门解锁成功，POST /login 仍返回 HTTP 419 Page Expired，未登录成功。截图：reports/real-login-check/tester-retry-20261125_135958.png；无错误密码场景或通知发送。

- 新增人工对照证据（2026-11-25）：用户反馈 Mac 手动登录也跳转 419，Windows 登录正常。该现象尚不能证明按操作系统实施风控；需控制两端浏览器/版本、入口、网络与新建会话条件，优先比较登录 POST 的 Cookie、Origin/Referer、Set-Cookie 拒收原因及服务端 session/CSRF 关联。已有自动化证据为前端 hidden token 与 meta 一致，但不能据此证明与服务端 session 匹配。根因仍未确认，真实登录继续保持未验收。

- 真实登录复核（2026-11-25）：用户确认已更正并保存账号后，重新加载 tester 并核对实际凭据与 data/accounts.local.yaml 一致；框架正常登录仍返回 POST /login HTTP 419 Page Expired。追加规范域名、全新 Chromium context、未加载项目封装/HTTP 认证的独立对照：正常解锁密码门并刷新登录表单，提交前隐藏 token 与 meta 一致，仍返回 419。问题可在框架外复现，具体根因尚未确认；已暂停继续提交账号，等待普通浏览器手动登录对照，若同样失败需检查站点会话/CSRF 服务端流程。真实业务登录仍未验收。记录：reports/real-site-acceptance.json、reports/real-login-check/control-inspection.json；未记录密码、Cookie 或 Token 值。

- 真实站点接入进行中（2026-11-25）：dev 站点 https://dev.example.invalid 跳转至 hm60.zyqa.top，真实客户登录路径为 /account/login。已通过实际浏览器核对邮箱、密码、登录按钮三个唯一可见定位器，配置在忽略入库的 config/dev.local.yaml；密码门解锁及 LoginPage.open 真实预检通过。新增 config/<env>.local.yaml、data/accounts.local.yaml 深合并覆盖及按环境页面 profile；82 个单元测试通过，本地模拟 dev 两 worker 6/6 回归通过。tester 已有客户账号配置，admin 尚未配置；业务登录提交仍返回 HTTP 419 Page Expired，未确认登录成功或密码有效。已检查表单/CSRF 元数据及 Cookie 属性，不输出 Cookie/Token 值；已询问用户更正后的账号是否保存到实际读取的本机文件，继续核对会话流程。未发送真实通知。记录：reports/real-site-preflight.json、reports/real-login-check/tester-inspection.json。

- Phase 8 本地实现与验收完成（2026-11-25）：scripts/run_tests.py 提供 real/local/unit 三种模式，独立运行目录、日志/JUnit/执行摘要、pytest→HTML→通知顺序、子 pytest 通知抑制和退出码优先级。75 个单元测试通过；scripts/verify_phase8.py 的 6 个场景通过（两 worker 登录、单元编排、失败后生成报告、通知拒绝不改变成功码、HTML 异常返回 1、无测试保留 5）；本机 Webhook 证实通知在报告阶段之后，无真实飞书投递。修复旧 Allure historyId 参数碰撞导致的统计误去重；Phase 7 集成回归通过。GitHub workflow/composite action、Jenkins 示例及 README 已提供，工作流 actionlint 1.7.12、YAML/Bash 语法检查通过。GitHub/Jenkins 尚未远程执行，不能视为 CI/CD 生产验收完成。记录：reports/phase8-verification.json；JUnit：reports/phase8-unit-junit.xml。

- Phase 7 本地验收完成（2026-11-25）：实现飞书 interactive 卡片、按失败 owner 标签/配置 ID 提及负责人、当前运行 Allure 统计与重试去重、损坏结果降级到 pytest、Webhook 超时/最多 3 次重试（含首次最多 4 次发送）及 pytest_sessionfinish 集成。61 个单元测试通过；本地 Webhook 的 6 个场景通过：两 worker 并行与 HTTP 503 后重试成功、业务拒绝、成功测试的通知失败仍退出 0、禁用通知、当前 Allure 损坏降级、真实 HTTP 读取超时。旧结果不计入本次统计，worker 不重复发送；通知错误不改变 pytest 退出码。记录：reports/phase7-verification.json；单元记录：reports/phase7-unit-junit.xml。Phase 6 浏览器/附件/HTML 回归通过。未向真实飞书发送消息，真实群投递仍待 Webhook 与负责人 ID 配置后验收。

- Phase 6 本地验收完成（2026-11-25）：ReportManager、静态业务步骤/title/description、失败 PNG/HTML/Trace 与错误日志附件、environment.properties、结果归档和 HTML 生成/打开脚本已实现。36 个单元测试通过；6 个登录用例正常通过，3 个故障符合预期；Allure 原始结果为 passed=6、failed=2、broken=1，20 个附件文件有效，步骤/说明/执行时间/环境字段通过检查。HTML 已生成并经本地 Chromium 渲染及截图检查。独立生成和归档 CLI、--clean-results 及 --clean-alluredir 环境信息兼容已验证。记录：reports/phase6-verification.json；标准 HTML：reports/allure-report/index.html；截图：reports/phase6-20261124_180000-d88c486a/allure-overview.png。
- Allure 工具链：Homebrew 因当前 macOS 的 Xcode 要求未能安装 Java，改用项目内 .tools/allure（Allure 2.46.2，Maven Central）及 .tools/java（Adoptium Temurin JRE 17.0.21.1+2）。ReportManager 优先查找系统 CLI，无系统 CLI 时自动使用本地工具；本地 Java 只对生成报告子进程设置 JAVA_HOME。.tools 已忽略入库，新机器需另行安装 Allure CLI/Java。

- Phase 2.7 完成（2026-11-24）：新增 tests/unit/ 下的配置、账号、YAML、路径、时间与日志单元验证，29/29 通过（0.25 秒），无需浏览器。单例、环境变量与临时数据隔离；日志在子进程验证。修复 AccountManager.load 显式切换环境仍沿用旧环境，以及 ConfigManager 缺少可选 notification 段时 KeyError 两处缺陷。修复后本地模拟登录回归 6/6 通过（9.82 秒）。JUnit 报告：reports/phase27-junit.xml。

- Phase 5.4 本地模拟登录验收通过（2026-11-24）：scripts/verify_phase54.py 复用正式 6 个登录用例，并注入登录后正文失败、登录页 setup 失败、PNG 捕获异常 3 个故障。6 个正常用例通过，3 个故障符合预期；页面关闭前已保存预期证据，PNG 签名、HTML 页面内容、Trace ZIP 完整性通过；PNG 异常时 HTML/Trace 仍生成，原始测试失败保留；9 个 UI 场景资源全部释放，成功用例不保存证据，目录命名唯一。内部 pytest 退出码 1 为故障注入预期，验证器退出 0，详情见 reports/phase54-verification.json。未覆盖真实站点、并行、重试或多引擎。

- 2026-11-24 环境修复完成：旧 Windows 环境保留为 .venv-windows-backup-20261124-165633；使用本机 Python 3.10.20 重建 .venv，按 requirements.txt 安装依赖，并安装 Chromium v1124 与 FFMPEG。VS Code 默认解释器改为 .venv/bin/python；备份目录已加入 .gitignore。
- 环境验证：pip check 通过；pytest --collect-only -q 正常加载，因没有测试用例退出码为 5；scripts/smoke_phase3.py 本地 HTML 冒烟 4/4 通过，浏览器启动/关闭、页面操作、PNG/HTML/Trace 及截图 API 均通过。此结果不代表 Phase 5.2 pytest 失败钩子或真实站点登录已验收。
- 本次对 21 个 Python 文件进行语法解析，全部通过；不代表依赖、导入或业务运行验证通过。
- 2026-11-24 Phase 5.2 本地 Chromium 验证通过：临时 pytest 验证脚本直接加载项目根级与 tests/conftest.py，使用本地 file HTML；4 个正常用例通过（默认账号/POM、admin/tester 两个参数化实例、独立页面），3 个故意注入的失败符合预期（call、页面创建后的 setup、页面创建前的 setup）。失败页面生成非空 PNG/HTML/Trace，Trace ZIP 完整性通过；成功页面不保存 Trace，各 UI 场景结束后 Page/Context/浏览器均关闭。验证器退出码 0；内部 pytest 因故意失败退出码 1。详情：reports/phase52-verification.json；临时脚本位于 /private/tmp/email-phase52-check。未覆盖真实登录、xdist、重试、多引擎、有头模式或 teardown 后取证。
- Phase 3 冒烟脚本使用本地 HTML 页面，2026-11-24 重跑 4/4 通过；此结果不等于真实站点登录回归通过。
- Phase 5.3 已实现 tests/test_login.py：成功登录 2 个角色、错误密码 1 个场景、POM 空凭据校验 3 个场景。补充 HomePage.wait_until_loaded 与 LoginPage.wait_for_error 显式等待。scripts/verify_phase53.py 用假账号及全请求拦截模拟站点，6/6 通过（9.86 秒），记录见 reports/phase53-verification.json；真实站点路由、定位器、账号和显示名称仍待验收。空凭据场景验证 POM 输入校验，不代表站点表单校验。
- 当前目录未发现 .git，无法通过提交历史核对开发进度。

### 下一步

1. 完成 Phase 5.3 真实站点验收：登录路由及表单预检已通过；已确认账号来源生效；完成普通浏览器登录对照，排查框架外也能复现的 419，再核对登录后页面与身份标识。
2. 在目标 GitHub 仓库实际触发工作流，配置变量/Secret 后验收定时真实回归；可选 Jenkins 服务端验收。Phase 8 本地代码和调试已完成。
3. 配置真实 Webhook 与负责人 ID 后，验收真实飞书群投递。


### Phase 7 配置与调试

卡片字段和提及方式参考[飞书自定义机器人官方指南](https://open.feishu.cn/document/client-docs/bot-v3/add-custom-bot?lang=zh-CN)。Webhook 通过环境变量注入，不写入仓库。

```bash
# 仅本机模拟，不发送真实飞书消息
python scripts/verify_phase7.py

# 配置真实地址后，显式启用通知（会向配置的 Webhook 投递）
export UI_TEST_WEBHOOK_URL="替换为你的真实飞书 Webhook"
pytest --env=test --clean-results --notify

# 覆盖 YAML 中的 enabled，强制禁用通知
pytest tests/unit --no-notify
```

`notification.enabled` 是默认开关，`--notify` 显式开启，`--no-notify` 显式关闭；两个参数不能同时使用。`--collect-only` 和 xdist worker 均不发送。每次通知的投递状态写入当前结果目录的 `notification-summary.json`。通过率为成功数/全部用例数，包含 skipped；无结果时为 0%。当前运行文件与旧文件隔离，Allure 结果缺失/损坏/统计不一致时采用本次 pytest 报告。

可在环境 YAML 的 `notification` 段配置下列非敏感字段：

```yaml
notification:
  enabled: false
  project_name: "UI自动化测试平台"
  owners: ["ou_replace_with_your_open_id"]  # 无用例 owner 时的后备负责人
  max_attempts: 4       # 首次发送 + 最多 3 次重试
  timeout_seconds: 5.0  # 连接和读取超时
  retry_interval: 0.5  # 指数退避，上限 5 秒
  report_url: ""       # 可选，已发布的 HTTP/HTTPS 报告链接
```

用例可标记 `@pytest.mark.owner("ou_your_open_id")`；也支持多个 ID，并写入 Allure owner 标签。只在失败时提及失败用例负责人，缺少标签则回退到 `notification.owners`。必须使用真实 Open ID/User ID，账号的 `real_name` 只用于页面显示身份，不能当作飞书 ID。模板默认不 @ 所有人。真实群投递未包含在本地验收中。

### Phase 8 一键编排与 CI

- 本地模拟完整运行：`python scripts/run_tests.py --mode local --env test --workers 2 --no-notify`。
- 无浏览器单元编排：`python scripts/run_tests.py --mode unit --env test --no-notify`。
- 全链路故障注入验收：`python scripts/verify_phase8.py`，仅使用本地页面和本机 Webhook。
- 每次产物：`reports/runs/<时间戳>-<ID>/`，包含 pytest.log、junit.xml、allure-results、allure-report 和 run-summary.json。支持 `--tests`、`--workers`、`--reruns`、`-m`、`-k`、`--headed`、`--skip-report`。
- 测试失败保留 pytest 退出码；测试成功但要求的 HTML 失败返回 1；通知失败不影响测试码。报告失败通知以红色显示编排异常，同时保留真正的 pytest 码。
- GitHub Actions：main/master push、PR、手动及 UTC 18:00（北京时间次日 02:00）触发本地验证。真实回归只在手动选择 real_regression，或 schedule 且 UI_REAL_REGRESSION_ENABLED=true 时运行。产物通过 artifact 交付，不自动发布公开站点。
- Jenkins 默认 local，按 BUILD_NUMBER 隔离 JUnit/HTML/日志和附件。示例依赖预装工具链及配置凭据，尚未服务端验收。
- 配置、Secrets 名称、工具安装和扩展规则见根目录 README.md。当前目录没有 .git，未推送或触发任何远程 CI。
