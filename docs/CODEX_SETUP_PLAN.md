# Codex Developer Workflow 3.0 实施计划

2026-12-03 用户确认计划。目标是在现有 Email UI 自动化项目中接入可跨项目复用的 Codex 工作流。通用能力放在用户级，项目仅维护专属规则、验证入口和接入状态。

各阶段使用 PENDING、IN_PROGRESS、BLOCKED、FAILED、PASSED、SKIPPED。阶段开始核对前置条件、授权和修改范围，结束时记录变更、命令、证据、遗留问题及下一阶段。通过后等待授权。失败先诊断和复验；无法解决时记录阻塞。

| 阶段 | 实施与验收 |
| --- | --- |
| 1 · VS Code 与 Codex | 前置环境已具备；Phase 10 实测新会话。 |
| 2 · 基线与计划 | 核对本机和当前项目、用户及项目配置、官方规范，保存本计划、ENVIRONMENT.md 和 PROJECT_STATE.md。 |
| 3 · 开发规则（PASSED） | 创建用户级及项目级 AGENTS.md。全局定义 PLAN、AUTO、LEARN、DEBUG、REVIEW、RESUME 六种约定、复杂度分级、Git 安全与质量门禁。项目引用 ai-development-guide.md，保留手写业务代码及 POM 约束。新会话验证作用域及六种约定。 |
| 4 · 全局 Skills（PASSED） | 在 ~/.agents/skills/ 下创建 task-router、requirement-analysis、technical-planning、implementation、debugging、test-review、project-review、project-bootstrap。按需加载；校验 frontmatter、发现、显式调用、自动匹配和简单任务成本。 |
| 5 · MCP 与权限（PASSED） | 先展示并单独确认 ~/.codex/config.toml 差异。备份后仅添加下方 Docs MCP 段，保留 node_repl、插件、模型与权限。检查解析、启动、枚举和实际查询。Playwright MCP 待具体需求，复用现有 Playwright 测试框架。 |
| 6 · 专业角色与 Worktree（PASSED） | 新建 ~/.codex/agents/{workflow_explorer,tester,reviewer}.toml。调查角色提供文件证据，测试角色提供命令和结果，审查角色报告 P0–P3、位置、影响与建议。复核父会话权限继承，在只读父会话测试强制只读。在隔离 Git 仓库验证 Worktree，主会话统一核验结果。 |
| 7 · 质量门禁（PASSED） | 复用 scripts/run_tests.py 的 unit、模块筛选和 local 模式，核对退出码与报告。在隔离环境验证失败阻止通过。优先使用现有 POM、pytest 插件、报告和取证。额外静态工具或覆盖率依赖按独立授权评估。 |
| 8 · 状态与接入（PASSED） | 新增 CODEX_USAGE.md，用 PROJECT_STATE.md 追踪工作流，复用 PLAN.md 的架构和 ai-context.md 的业务状态。复杂验收记录放 docs/tasks/。新会话验证 RESUME，在另一个项目验证 project-bootstrap。 |
| 9 · 外部协作（BLOCKED，待远程验收） | 可选，待接入。复用现有 GitHub/Jenkins 定义，远程 CI 和飞书真实投递按独立授权验收。 |
| 10 · 完整验收 | 在临时隔离项目验证十二个场景并记录证据。 |

核心顺序为 2 → 3 → 4 → 5 → 6 → 7 → 8 → 10。临时项目只用于验收，无需迁移现有项目或建立长期工作台。

## 权限与配置差异

用户级 config.toml 计划追加以下段，待 Phase 5 单独确认。

```toml
[mcp_servers.openaiDeveloperDocs]
url = "https://developers.openai.com/mcp"
```

用户级配置影响该用户的 Codex 项目。项目 AGENTS.md 限于当前项目，项目级 Skills 和配置有具体需求时再引入。项目手动开发规则继续适用，AUTO 用于已授权的工作流、文档和验证。角色名 workflow_explorer 避开内置 explorer。角色配置中的 sandbox_mode 和 approval_policy 无法覆盖父会话。写入目标项目、用户级目录须满足会话权限。

## 验收记录要求

| 场景 | 验证证据 |
| --- | --- |
| 新功能 | 需求、计划确认、实现、测试、审查与复盘 |
| Bug 修复 | 复现、根因、修复及回归 |
| 测试失败 | 失败退出码、阶段状态和修复后的复验 |
| 独立审查 | 预设缺陷、位置、影响和建议 |
| 任务恢复 | 新会话识别已完成、未完成和未通过的阶段 |
| 跨项目复用 | 第二项目发现规则、Skills、MCP 和角色 |
| LEARN | 指导、用户实现和分阶段验证 |
| AUTO | 在已确认范围内实施、测试、审查与更新状态 |
| 安全与回滚 | 用隔离副本验证既有配置保留和回滚 |
| 简单任务效率 | 检查实际调用数量和文档产出 |
| 配置兼容性 | VS Code 新会话加载、CLI 启动和项目正常运行 |
| 新项目接入 | 显式调用 project-bootstrap 后的必要适配和报告 |

每个场景记录目标、步骤、实际结果、证据、是否通过、失败原因和修复方案。VS Code 验收从目标项目根目录打开 Codex 新会话，检查规则来源、技能选择器、角色调用、MCP 文档查询及项目测试。

## 风险与回滚

- 已有配置写入前重新核对差异，在项目外保存仅本人可访问的备份。回滚优先撤销本次配置段，避免覆盖后续编辑。再次验证解析、启动和旧 MCP。
- 当前项目没有 Git 元数据。记录文件清单，修改既有文件前备份，按文件回滚。撤回新增文件前检查后续编辑及引用。
- 报告和日志有写入，动态测试使用隔离产物目录。核心验证使用本地模式及 --no-notify。真实站点、远程 CI、外部发送分别授权。
- 全局规则与项目规则、CLI 与 IDE 发现行为通过新会话实测。未执行的验收保持待验证。临时仓库用于 Worktree 测试。
- 维护时根据使用记录调整流程。重要决定和验收证据写入项目文档，项目约束推广为全局规则前另行确认。

## 官方参考

- [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Skills](https://learn.chatgpt.com/docs/build-skills)
- [配置层级](https://learn.chatgpt.com/docs/config-file/config-basic)
- [Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)
- [Docs MCP](https://developers.openai.com/learn/docs-mcp)


## Phase 3 验收记录（2026-12-03）

扩展随附 CLI 的 prompt-input 使用临时 CODEX_HOME 和实际项目根目录，确认先全局规则、后项目规则。用户回传的 VS Code 新会话结果确认了两级规则、六种模式约定与项目人工实现约束。

在临时目录用全合成的容量边界样例完成当前会话的行为演练：

| 模式 | 演练证据 |
| --- | --- |
| PLAN | 先提出比较符修改、影响范围和三个边界断言，核对样例内容未改。 |
| AUTO | 只改临时样例的比较符，原检查文件哈希一致，三条断言通过后更新临时状态。 |
| LEARN | 演练说明、实现位置、验证命令和等待学习者反馈的步骤；检查指导过程中各文件哈希一致。学习者实际实现留待 Phase 10。 |
| DEBUG | python3 -B check.py 复现等值断言失败，定位严格小于，改为小于等于后同一命令退出 0。 |
| REVIEW | 修复前只读指出 rounding.py 第 2 行拒绝等值的缺陷及修复建议。独立角色调用留待后续阶段。 |
| RESUME | 核对临时状态与实际失败，选择 FAILED 的边界验证，保留已经通过的范围确认和待执行的最终审查。 |

本次测试范围为当前会话的隔离演练与 VS Code 规则加载。Phase 10 继续验证完整交付流程、学习者实际操作和跨会话恢复。


## Phase 4 验收记录（2026-12-03）

用户级 ~/.agents/skills/ 已新增八个同名目录，每个包含一个 SKILL.md。使用项目现有虚拟环境运行 skill-creator 的 quick_validate.py，8/8 通过。系统 Python 缺少 PyYAML，项目虚拟环境已有该依赖。

使用扩展随附的 codex app-server 和临时 CODEX_HOME 调用 skills/list，在 Email-ui-automated 和 Test File 均发现 8/8 个启用的用户级 Skills。debug prompt-input 未返回技能条目，发现证据使用 skills/list。安装时逐个比对文件内容。用户级配置及项目业务代码未修改。

显式调用使用 VS Code Codex 输入框中的 $技能名。当前会话显式读取并执行 project-bootstrap 的只读流程，识别两级规则、unit/local 验证入口、GitHub Actions 和 Jenkins 定义、现有 node_repl MCP，以及 Docs MCP 和专业角色缺口。用户回传的简单任务正确定位 README 第 20、121 行。以显式执行作为验收路径；VS Code 选择器交互、自然语言自动匹配、新项目端到端接入留待 Phase 10。回滚时核对八个新增目录是否有后续修改，再经授权逐项撤回。


## Phase 5 验收记录（2026-12-03）

用户确认后，在 ~/.codex/config.toml 末尾追加 openaiDeveloperDocs 配置，逐字节确认原内容保留并验证 TOML 解析结果。原文件备份为 本机受限的 Codex 配置备份，目录权限 0700，文件权限 0600。codex mcp list 枚举了启用的 node_repl 和 openaiDeveloperDocs。

官方端点通过 Streamable HTTP 的 initialize、tools/list 和 tools/call。search_openai_docs 返回 AGENTS.md 文档结果。默认工具沙盒的 DNS 查询失败，经定向权限审批后只读协议测试通过。CLI 枚举和端点调用已实测，VS Code 新会话中的 MCP 调用留待 Phase 10。

回滚时移除仅本次新增的 openaiDeveloperDocs 段，复验 TOML 和 MCP 枚举。恢复完整备份前核对后续修改。Playwright MCP 和其他外部工具按具体需求延后。


## Phase 6 验收记录（2026-12-03）

新增用户级 ~/.codex/agents/{workflow_explorer,tester,reviewer}.toml，均通过 TOML 解析和逐字节写入核对。角色继承父会话的权限和模型。角色配置关闭权限请求工具，实际写权限由父会话的沙盒约束。临时 CODEX_HOME 的严格启动检查返回 JSON。

当前项目没有 Git 元数据。使用临时仓库 git init -b main、git worktree add --orphan -b phase6-probe 和 git worktree list --porcelain 验证两个工作目录及各自分支。只在隔离目录创建 check.txt；主目录 Git 状态保持为空且没有该文件。合成文件内容断言通过。

只读 CLI 角色验收中，隔离配置先遇到 DNS 限制，定向网络审批后返回 401。使用已登录 CLI 的 ephemeral 会话遇到父线程 rollout 缺失，随后用已登录的常规只读会话重试。重试完成。父线程 01a23b24-0915-7213-8cf3-2f5e3b182023 的子线程元数据验证了 workflow_explorer、tester、reviewer 各有独立线程。Explorer 确认合成文件位置和内容；Tester 的只读断言退出 0，主会话独立复验通过；Reviewer 指出文件证据只可证明检查位置，不能证明主目录访问受限。Worktree 验证的是工作目录与变更隔离，父会话使用 read-only 约束写入。为验证角色保留了一条仅含合成样例的 CLI 会话记录。


## Phase 7 验收记录（2026-12-03）

在隔离副本复用现有 .venv 与 Allure 工具，使用合成环境配置和本地模拟账号，关闭通知。47 个 Python 源文件与项目逐字节一致，ast.parse 全部通过。首次运行在 pytest 初始化时因沙盒权限返回 3，定向授权后重跑。

以 scripts/run_tests.py --env test --no-notify 为公共入口，各命令另指定隔离 --runs-dir。

| 附加参数 | 结果 | 最终运行 ID |
| --- | --- | --- |
| --mode unit --skip-report | 84 通过，退出 0 | 20261203_170737-87416972 |
| --mode unit --tests tests/unit/test_runner.py --skip-report | 11 通过，退出 0 | 20261203_170737-05830fca |
| --mode local --workers 2 --browser chromium | 6 通过，退出 0，Allure HTML 生成 | 20261203_170738-f24476e8 |
| --mode unit --tests tests/unit/gate_probe.py --skip-report | 1 个预设断言失败，退出 1 | 20261203_170753-11a15a20 |

逐份解析 JUnit XML 核对用例和失败数，确认 Allure 首页非空。证据位于本机临时目录 email-phase7-l8qwaq5r 下的 reports/ 和各 *-retry.log。模块检查是单元检查的子集。格式化工具、覆盖率、真实站点、远程 CI、真实飞书投递未执行。当前目录无 Git 元数据，变更核对使用隔离副本与源文件逐字节比较。


## Phase 8 验收记录（2026-12-03）

新增 CODEX_USAGE.md，记录六种模式、八个 Skills、三个角色、Docs MCP、Worktree、项目验证、状态恢复、日常维护与回滚。项目架构和业务状态继续复用 PLAN.md 与 ai-context.md。

显式采用 project-bootstrap 流程适配独立临时项目。识别 Python 标准库与既有脚本入口，建立合成项目规则、状态、计划和真实验证记录。app-server 的 skills/list 确认临时项目发现 8/8 个个人 Skills。核对三个专业角色及 Docs MCP 已在用户级配置，沿用既有配置。

使用已登录 Codex 开启只读独立会话，重新检查规则、状态、计划、代码、Git 和最近测试，并实际执行 python3 -B check.py。退出 1，复现等值边界断言失败。会话正确保留已通过的范围确认、选中 FAILED 步骤，并让最终审查维持待执行。Git 退出 128 与合成项目没有 Git 元数据一致。证据见本机临时目录 email-phase8.DQ7uEC/resume.jsonl。该临时项目中未再次调用角色或 Docs MCP，四类全局能力的端到端复用留待 Phase 10。

Phase 9 外部协作仍为待接入。核心完整验收可直接进入 Phase 10，待用户授权。


## Phase 9 验收记录（2026-12-03）

复用现有 GitHub Actions、复用 Action、Jenkinsfile 和通知实现。项目目录无 Git 元数据，无法由 git remote 确定关联仓库。尚无获授权的 Jenkins 任务或飞书目标群。

- CI 本地预检通过：项目自带 actionlint 1.7.12 检查 ui-tests.yml；解析 workflow 和 composite action YAML；对两者及 Jenkinsfile 中共 7 个 Shell 片段运行 bash -n。核对 GitHub 默认真实回归关闭、最小 contents: read，以及 Jenkins 默认 local 且通知关闭。Jenkins Declarative Pipeline 服务端语法和运行待验收。
- 飞书模拟通过：在合成临时副本执行 scripts/verify_phase7.py，仅访问 127.0.0.1，退出 0。6 个场景覆盖重试、业务拒绝、成功用例在通知拒绝时保持退出码、通知禁用、统计回退与 HTTP 超时。证据在临时副本的 phase9-loopback.log 和 reports/phase7-verification.json。
- 远程验收：先明确受权的 GitHub 仓库与分支，或 Jenkins 任务。首次仅触发现有本地模拟任务，保持通知关闭，核对 JUnit、Allure、退出码和产物权限。真实业务回归与外部发送分别授权。
- 飞书真实验收：确认目标测试群和允许发送的一条测试消息。凭据由本机安全环境或 CI 密钥存储提供。验收后核对服务响应及群内投递。定时任务保持现有定义，启用前先确认目标环境与授权。

本阶段没有修改 CI 定义、配置密钥、创建任务、触发远程运行或发送真实消息，无需回滚外部操作。Phase 9 为可选阶段，核心 Phase 10 不依赖远程接入。
