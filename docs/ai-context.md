# AI Project Context

## 当前阶段

dev 真实登录验收进行中。正式流程已支持登录后的第二次密码门。2026-12-01 用 tester 在两个全新有头会话复测，两次密码门均验证成功，账号页一次返回 200，一次返回 302 并跳回登录页。返回 200 的页面未找到匹配的可见邮箱或配置姓名，账号身份仍待核对。远程 CI 和真实飞书仍待验收。

## 已完成

- [x] 项目初始化（Phase 1：依赖/配置/数据/目录骨架）
- [x] utils 工具（yaml_utils / path_utils / time_utils）
- [x] core/logger.py：loguru 全局日志（按天滚动/保留/线程安全）
- [x] core/config_manager.py：ConfigManager（多环境加载/合并/单例/环境变量覆盖）

- [x] core/account_manager.py：多环境取号、环境变量覆盖、密码脱敏
- [x] Phase 3：BrowserManager / BasePage / ScreenshotManager
- [x] Phase 4：LoginPage / HomePage / 集中定位器（代码完成，真实业务验收待补）
- [x] 根级 conftest.py：运行参数、配置 fixture、worker 日志隔离、多账号参数化

## 进行中

- [x] Phase 5.2：tests/conftest.py 已实现并通过本地 Chromium 的成功、正文失败、setup 失败及资源释放验证
- [ ] Phase 5.3：tests/test_login.py 已实现，本地模拟调试 6/6 通过；真实站点路由、定位器、账号与显示名称约定待验收
- [x] Phase 5.4：复用 5.3 登录用例，本地模拟故障注入验收通过；真实站点验收仍待完成

## 待完成与待开始

- [x] Phase 2.7：核心模块独立单元验证 29/29 通过（2026-11-24）
- [ ] Phase 4：真实站点路由、定位器与登录流程验收
- [x] Phase 6：报告系统已完成，本地结果/附件/环境/HTML 渲染验收通过
- [x] Phase 7：飞书卡片、当前运行统计、重试/超时、pytest 收尾及降级本地验收通过；真实群投递待完成
- [x] Phase 8.1/8.4：一键运行编排与 README，本地验收完成
- [ ] Phase 8.2/8.3：GitHub/Jenkins 定义已提供；工作流静态检查通过，远程执行待验收

## 验证状态

- 本机 Chrome 人工对照（2026-11-25）：用户确认在平常的本机 Chrome 窗口使用同一 tester 邮箱和密码成功登录；待对照本机 Chrome 无痕窗口的手动登录结果。自动化新 Chromium 会话仍返回 HTTP 419，业务登录用例尚未通过。记录：reports/real-site-acceptance.json。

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
- 2026-11-24：21 个 Python 文件语法解析通过；依赖安装及 pytest 加载已验证，本地 HTML 冒烟 4/4 通过，真实业务运行待验证。
- 2026-11-24 Phase 5.2 本地 Chromium 验证通过：临时 pytest 验证脚本直接加载项目根级与 tests/conftest.py，使用本地 file HTML；4 个正常用例通过（默认账号/POM、admin/tester 两个参数化实例、独立页面），3 个故意注入的失败符合预期（call、页面创建后的 setup、页面创建前的 setup）。失败页面生成非空 PNG/HTML/Trace，Trace ZIP 完整性通过；成功页面不保存 Trace，各 UI 场景结束后 Page/Context/浏览器均关闭。验证器退出码 0；内部 pytest 因故意失败退出码 1。详情：reports/phase52-verification.json；临时脚本位于 /private/tmp/email-phase52-check。未覆盖真实登录、xdist、重试、多引擎、有头模式或 teardown 后取证。
- scripts/smoke_phase3.py 使用本地 HTML 页面；2026-11-24 已重新运行，4/4 通过。
- tests/test_login.py 已包含 admin/tester 成功登录、tester 错误密码，以及 3 种 POM 空凭据校验；后者不代表真实表单空值校验。scripts/verify_phase53.py 注入假账号并拦截全部浏览器请求，在本地模拟异步登录/错误提示，6/6 通过（9.86 秒），记录见 reports/phase53-verification.json。真实站点尚未验证，首页名称暂按 account.real_name 或 username 匹配。
- 当前目录未发现 .git，无法核对提交历史。

## 技术约束

- 必须使用 pytest
- 必须使用 POM（Page Object Model）
- 禁止测试代码直接操作 selector
- Python 3.10+ / Playwright / Allure / yaml / loguru
- 全部代码：PEP8 + 类型注解 + 模块化 + 异常处理完整

## 关键文件速览

| 文件 | 职责 |
|---|---|
| utils/yaml_utils.py | YAML 安全加载/深合并/环境变量占位符 |
| utils/path_utils.py | 路径常量/目录自动创建 |
| core/config_manager.py | ConfigManager 单例，Settings dataclass 暴露配置 |
| core/logger.py | loguru 全局日志（get_logger/setup_logger） |
| config/{env}.yaml | 四套环境配置（dev/test/staging/prod） |
| data/accounts.yaml | 多账号集中管理（按环境隔离） |
| core/account_manager.py | 多账号读取、环境变量覆盖、密码脱敏 |
| core/browser_manager.py | 浏览器启动、独立 Context、Trace 与资源释放 |
| core/base_page.py | 页面基础操作与密码门处理 |
| core/screenshot_manager.py | PNG / HTML / Trace 取证 |
| pages/ | 登录页、首页与集中定位器 |
| conftest.py | pytest 参数、配置初始化、多账号参数化 |
| tests/conftest.py | 测试 fixture 与失败钩子已通过本地运行验证 |
| scripts/smoke_phase3.py | 本地 HTML 冒烟验证 |
| tests/test_login.py | 登录成功、错误密码及 POM 空凭据校验 |
| tests/unit/ | 无浏览器单元验证（当前 82 个用例） |
| scripts/verify_phase53.py | 用假账号和请求拦截调试真实登录用例，不访问外部站点 |
| scripts/verify_phase54.py | 故障注入、关闭前取证、证据文件完整性及资源释放验证 |
| core/report_manager.py | Allure 步骤/附件、环境信息、归档及 CLI 调用 |
| scripts/generate_report.py | 报告生成/重建/打开和原始结果归档 |
| scripts/verify_phase6.py | Allure 原始数据、HTML 与浏览器渲染验收 |
| notification/results.py | 当前 Allure 结果解析、重试去重与通过率统计 |
| notification/templates/feishu_card.py | 飞书 interactive 卡片和失败负责人提及 |
| notification/feishu_notifier.py | Webhook、超时、有界重试与安全降级 |
| notification/pytest_plugin.py | 控制进程收尾通知、当前运行隔离与 pytest 统计回退 |
| scripts/verify_phase7.py | 本地模拟 Webhook 集成验证 |
| scripts/run_tests.py | pytest→HTML→通知编排、隔离产物与退出码 |
| scripts/local_pytest.py / local_site.py | 本地模拟入口及可传递给 xdist worker 的插件 |
| scripts/verify_phase8.py | 6 个本地全链路/故障编排场景验证 |
| .github/workflows/ui-tests.yml | 本地验证及可选真实定时回归 |
| Jenkinsfile | 可选 Jenkins 示例，按构建隔离产物 |
| README.md | 安装、一键运行、配置、CI 和扩展说明 |
| docs/PLAN.md | 完整开发计划、通知配置与调试说明 |

## 运行方式

```bash
pip install -r requirements.txt
playwright install chromium
python scripts/smoke_phase3.py  # 本地 HTML 冒烟验证
pytest tests/unit --reruns=0 -q  # 无浏览器单元验证（现 82 个）
python scripts/verify_phase53.py  # 本地模拟站点调试，6 个用例
python scripts/verify_phase54.py  # 本地取证故障注入；内部故意失败，验证器成功时退出 0
python scripts/verify_phase6.py  # Allure 完整本地验收，报告按运行目录隔离
python scripts/verify_phase7.py  # 本地 Webhook 验证，不向真实飞书发送消息
python scripts/run_tests.py --mode local --env test --workers 2 --no-notify
python scripts/run_tests.py --mode unit --env test --no-notify
python scripts/verify_phase8.py  # 本地一键编排验收
python scripts/generate_report.py --clean  # 默认 reports/allure-results → reports/allure-report
python scripts/generate_report.py --open  # 启动本地服务打开报告
pytest --env=test tests/test_login.py  # 真实站点需先对齐配置和定位器
pytest --env=dev --headed --browser=firefox   # 指定环境/浏览器/有头
```

## 下一步

1. 账号来源已确认；根据 Mac 手动 419 / Windows 正常的反馈，控制浏览器、入口、网络及新会话条件，排查 POST /login 419，成功后确认账户页面与身份标识。
2. 在目标 GitHub 仓库实际触发工作流；配置 CI 变量和 Secrets 后验收真实定时回归。可选部署 Jenkins 示例并验收。
3. 配置真实 Webhook 与 owner ID 后验收实际飞书群投递；具体配置见 PLAN.md 的 Phase 7 配置与调试。
