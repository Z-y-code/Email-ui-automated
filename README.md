# Email UI 自动化测试平台

Python + Playwright + pytest，采用 POM，支持多环境、多账号、失败取证、Allure 和飞书通知。当前真实站点的路由、定位器、账号及真实飞书群投递仍待验收；本地模拟验证可直接运行。

## 安装

推荐使用已验证的 Python 3.10。虚拟环境必须在目标操作系统上重建，不能复制 Windows 的 `.venv` 到 macOS/Linux。

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Windows PowerShell 使用 `.venv\Scripts\Activate.ps1`。Linux 可使用 `python -m playwright install --with-deps chromium` 安装浏览器系统依赖。Firefox/WebKit 需分别安装对应浏览器。

生成 HTML 需要 Java 17 和 Allure CLI。推荐已验证的 Allure 2.46.2；将 `allure` 加入 PATH，或放入 `.tools/allure/bin/allure`。当前 Mac 的独立 Java 位于 `.tools/java/Contents/Home`，报告管理器会自动使用它；`.tools` 不入库，不会随项目分发。新机器应安装本机 Java，设置 `JAVA_HOME`。GitHub Actions 的 setup action 会自动安装工具链。

## 一键执行

```bash
# 无浏览器单元测试，然后生成 HTML
python scripts/run_tests.py --mode unit --env test --no-notify

# 本地模拟站点，假账号，浏览器请求全部拦截；支持并行
python scripts/run_tests.py --mode local --env test --workers 2 --no-notify

# 已对齐真实站点配置后运行，默认模式为 real
python scripts/run_tests.py --env test --browser chromium --no-notify

# 选择测试、标记或关键字；默认不重试，可显式修改
python scripts/run_tests.py --mode real --tests tests/test_login.py -m smoke --reruns 1

# 只执行测试，明确跳过 HTML 生成
python scripts/run_tests.py --mode unit --skip-report --no-notify
```

顺序为 **pytest → 尝试生成 Allure HTML → 可选通知**。子 pytest 固定禁用通知，编排脚本只在报告阶段结束后发送一次通知流程。`local`/`unit` 模式默认不通知，需显式 `--notify`；`real` 模式遵循 YAML 的 `notification.enabled`，可用 `--notify`/`--no-notify` 覆盖。

每次创建 `reports/runs/<时间戳>-<唯一标识>/`：

| 文件/目录 | 内容 |
|---|---|
| `pytest.log` | 完整测试输出 |
| `junit.xml` | CI 测试结果 |
| `allure-results/` | 原始结果、环境信息、附件及本次执行摘要 |
| `allure-report/index.html` | 生成的 HTML 报告 |
| `run-summary.json` | 测试退出码、报告状态、通知结果和统计 |

失败截图、HTML 和 Trace 原件保存在 `screenshots/`；Allure 结果目录中也保存挂载后的附件副本。打开报告时启动 HTTP 服务，而不是直接双击 HTML：

```bash
python scripts/generate_report.py \
  --results reports/runs/<运行目录>/allure-results \
  --output reports/runs/<运行目录>/allure-report --clean --open
```

测试非零退出码优先保留；测试成功但要求的 HTML 生成失败则返回 `1`；通知失败不改变退出码。pytest 的 `2/3/4/5` 分别表示中断、内部错误、参数/配置错误、未收集到测试。`--skip-report` 不要求报告生成成功。

## 环境和账号

配置文件为 `config/dev.yaml`、`test.yaml`、`staging.yaml`、`prod.yaml`。环境选择优先级：命令行 `--env` > `UI_TEST_ENV` > `dev`。浏览器可用 `--browser` 覆盖，`--headed` 启用有头模式。

本机覆盖文件为 `config/<env>.local.yaml`，先与环境 YAML 深合并，再应用环境变量。账号文件 `data/accounts.local.yaml` 同样覆盖 `data/accounts.yaml`；这些 `.local.yaml` 文件已被忽略入库。真实测试账号应在本机文件或环境变量中配置，不需要在聊天中发送密码。

页面配置支持 `pages.login.path`、`pages.home.path` 和各自 `selectors`，定位器键名与 `pages/locators.py` 一致。例如本机 dev 店铺已核对的客户登录页：

```yaml
pages:
  login:
    path: /account/login
    selectors:
      USERNAME_INPUT: 'input[name="email"]'
      PASSWORD_INPUT: 'input#password[name="password"]'
      LOGIN_BUTTON: 'button#loginbtn'
```

`python scripts/inspect_site.py --env dev` 仅解锁现有密码门并核对登录表单，不提交业务账号；状态写入 `reports/real-site-preflight.json`。该预检成功不等于登录成功。登录后标识和错误提示必须由真实页面确认，不能沿用模拟页面的定位器。`local` 模式会固定恢复模拟页面契约，不受本机真实页面覆盖影响。

| 环境变量 | 用途 |
|---|---|
| `UI_TEST_BASE_URL` | 覆盖站点根地址 |
| `ACCOUNT_PREFIX_ADMIN_USERNAME/PASSWORD/REAL_NAME` | admin 账号及首页显示名 |
| `ACCOUNT_PREFIX_TESTER_USERNAME/PASSWORD/REAL_NAME` | tester 账号及首页显示名 |
| `UI_TEST_AUTH_USERNAME/PASSWORD` | Basic Auth/页面密码门凭据，按站点配置启用 |
| `UI_TEST_WEBHOOK_URL` | 飞书机器人地址 |

账号文件先合并本机覆盖，再按环境变量 > 当前环境账号组 > 默认账号组读取。不要将真实密码或 Webhook 写入仓库。模拟页面默认路由为 `/login`、`/home`，真实环境可通过页面配置覆盖；集中默认定位器见 `pages/locators.py`。首页名称匹配 `real_name`，为空时匹配 `username`，接入真实系统时需对齐这些约定。

## 飞书通知

```bash
export UI_TEST_WEBHOOK_URL="替换为真实地址"
python scripts/run_tests.py --mode real --env test --notify
```

可在环境 YAML 的 `notification` 中设置 `owners`、`max_attempts`（默认 4，首次 + 3 次重试）、`timeout_seconds`、`retry_interval`、`report_url`。`report_url` 应为已发布的 HTTP/HTTPS 报告或 CI 运行链接；可通过编排脚本 `--report-url` 覆盖。

用例使用 `@pytest.mark.owner("ou_your_open_id")` 指定负责人，缺省回退到 `notification.owners`。需要真实 Open ID/User ID；`real_name` 不是飞书 ID。仅失败时提及负责人，默认不 @ 所有人。通过率为成功数/全部数（包含跳过）；重试只统计最终结果；损坏 Allure 结果会回退到本次 pytest 摘要。协议见[飞书官方指南](https://open.feishu.cn/document/client-docs/bot-v3/add-custom-bot?lang=zh-CN)。

## GitHub Actions

工作流 `.github/workflows/ui-tests.yml` 在 main/master push、PR、手动触发及每日北京时间 02:00 运行。默认执行单元测试和本地模拟登录，产物保留 7 天，可从工作流运行页面下载；HTML 以 artifact 交付，未自动发布公开站点。

真实回归只在以下任一条件满足时执行：

- 手动运行时勾选 `real_regression`。
- 定时运行且 repository variable `UI_REAL_REGRESSION_ENABLED=true`。

先配置 repository variables `UI_TEST_BASE_URL`，以及可选的 `UI_ADMIN_REAL_NAME`、`UI_TESTER_REAL_NAME`。配置 secrets `UI_ADMIN_USERNAME`、`UI_ADMIN_PASSWORD`、`UI_TESTER_USERNAME`、`UI_TESTER_PASSWORD`；可选 `UI_TEST_WEBHOOK_URL`、`UI_TEST_AUTH_USERNAME`、`UI_TEST_AUTH_PASSWORD`。未配置 Webhook 时真实任务使用 `--no-notify`。

工作流使用 UTC cron `0 18 * * *`，对应北京时间次日 02:00；定时任务由默认分支上的工作流触发。参见 [GitHub 工作流语法](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)及[测试产物上传](https://github.com/actions/upload-artifact)。当前 CI 定义需提交到 GitHub 后实际验收，本地检查不能替代托管 runner 执行。

## Jenkins（可选）

`Jenkinsfile` 适用于已配置 Python 3.10、Java 17、Allure CLI 和浏览器系统库的 Linux/macOS agent。需安装 Pipeline、Credentials Binding、JUnit 插件；配置 SCM 后创建 Pipeline from SCM。默认 `MODE=local`，每天北京时间 02:00 按任务默认参数执行。

`MODE=real` 使用 Username/Password credentials `ui-admin`、`ui-tester`；勾选 NOTIFY 时读取 Secret text credential `ui-feishu-webhook`。真实站点地址通过 agent 环境变量 `UI_TEST_BASE_URL` 或环境 YAML 配置。若首页使用昵称，设置相应 `ACCOUNT_PREFIX_*_REAL_NAME`。运行目录按 `reports/jenkins/<BUILD_NUMBER>/` 隔离，JUnit 仅统计本次构建；报告和挂载的失败证据在 `post always` 归档，测试失败会使构建失败。该文件是可选流水线示例，尚未在 Jenkins 服务端验收。参考 [Jenkins Pipeline 文档](https://www.jenkins.io/doc/book/pipeline/)。

## 调试与验证

```bash
pytest tests/unit --reruns=0 --no-notify -q
python scripts/smoke_phase3.py
python scripts/verify_phase53.py
python scripts/verify_phase54.py
python scripts/verify_phase6.py
python scripts/verify_phase7.py
python scripts/verify_phase8.py
```

故障注入脚本内部出现 failed/error 是预期；以脚本最终退出码及 `reports/phase*-verification.json` 为准。验证器仅使用本地模拟站点/Webhook，真实站点登录、真实飞书投递和远程 CI 部署需分别验收。

## 扩展规则

新增页面在 `pages/` 中实现业务操作和显式等待，定位器集中到 `pages/locators.py`，测试层只调用 POM，不直接操作 selector。账号参数化使用 `@pytest.mark.accounts("admin", "tester")`。开发计划及最新验收状态见 `docs/PLAN.md`、`docs/ai-context.md`。
