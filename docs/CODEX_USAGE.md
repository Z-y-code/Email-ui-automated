# Codex 工作流使用说明

在项目根目录开启 Codex 会话。用户级 AGENTS.md 提供共用规则，项目 AGENTS.md 补充 Email UI 的 POM、验证入口和开发分工。项目业务代码由用户手写。CLI 和 VS Code 扩展使用同一用户配置时，可共享个人 Skills、专业角色与 Docs MCP。

## 工作模式

在请求开头指定模式。以下是项目工作流约定。

| 模式 | 请求示例 |
| --- | --- |
| PLAN | 调查登录用例的失败取证，列出影响、风险和验收条件，提交计划后等待确认。 |
| AUTO | 按已确认计划更新工作流文档，运行本地验证并记录证据。 |
| LEARN | 分阶段解释浏览器 fixture，给出实现位置和验证方法，等待我手写。 |
| DEBUG | 复现本地模拟登录失败，给出根因与回归方法。 |
| REVIEW | 只读审查变更，按严重程度给出位置、证据和建议。 |
| RESUME | 根据状态、实际代码和最新验证，恢复第一项未完成或未通过的任务。 |

## 显式调用 Skills

在 Codex 输入框用技能选择器插入 `$技能名`。自然语言可作为入口，任务匹配有疑问时用显式调用。

| Skill | 适用任务 |
| --- | --- |
| `$task-router` | 路径不明确的任务，选择模式与必要步骤 |
| `$requirement-analysis` | 需求边界和验收条件 |
| `$technical-planning` | 跨模块计划、测试与回滚 |
| `$implementation` | 授权范围内的实施和验证 |
| `$debugging` | 复现、根因与回归 |
| `$test-review` | 选择测试或独立审查 |
| `$project-review` | 收尾、证据和状态更新 |
| `$project-bootstrap` | 新项目接入并复用已有全局能力 |

## 专业角色、MCP 与 Worktree

在请求中明确指定 `workflow_explorer` 调查、`tester` 验证或 `reviewer` 审查。独立任务可并行分配。主会话复核文件、命令和退出码。角色继承父会话权限，强制只读时开启只读父会话。若 CLI 的临时会话无法启动角色，可在已登录的常规会话重试。

查询 Codex 或 OpenAI API 文档时可指定用 `openaiDeveloperDocs`。用 `codex mcp list` 查看配置状态，实测时再发送一条公开文档查询。VS Code 新会话的调用验收见实施计划。

Worktree 适用于已有 Git 仓库的独立任务。先检查 `git status --short --branch` 和 `git worktree list`，明确目标分支和目录，再使用 `git worktree add -b <分支> <目录> <基线>`。并行任务使用不同分支和目录，合入前做测试和审查。当前项目无 Git 元数据，Worktree 验证在临时仓库执行。

## 项目验证

从当前项目根目录运行已经验证的入口，默认关闭外部通知。

- 单元：`.venv/bin/python scripts/run_tests.py --mode unit --env test --skip-report --no-notify`
- 指定模块：在单元入口追加 `--tests tests/unit/test_runner.py`，或按目标模块替换路径。
- 本地 UI：`.venv/bin/python scripts/run_tests.py --mode local --env test --workers 2 --browser chromium --no-notify`

需要隔离报告时指定 `--runs-dir`。记录命令、退出码、用例数和证据位置。真实站点与真实投递另行授权，环境条件见 [README](../README.md)。

## 状态维护与新项目接入

- [工作流状态](PROJECT_STATE.md)追踪 Codex 接入阶段。[实施计划](CODEX_SETUP_PLAN.md)记录验收证据和待验证项。
- [业务计划与架构](PLAN.md)和[业务状态](ai-context.md)继续追踪实际业务。复杂任务在 docs/tasks/ 按需记录需求、计划、验证和审查，简单任务合并记录。
- 恢复时核对 AGENTS.md、对应状态与任务计划、实际代码、Git 状态和最近测试证据。发现文档落后时，以实际代码与已执行验证为准，并更新获授权的状态记录。
- 新项目从根目录调用 `$project-bootstrap`。先盘点技术栈、现有规则、质量命令与全局能力，再建立最少的项目规则和状态，并实际验证入口。项目级配置按实际需求引入。

## 维护与回滚

- 定期按实际使用证据核对重复规则、过时命令和长期闲置能力。升级或迁移前核对官方规范与当前版本。
- 扩展没有显示个人技能时，核对 `~/.agents/skills/<名称>/SKILL.md` 及 frontmatter，开启新会话重试。角色核对 `~/.codex/agents/`。没有 Git 根目录时从项目根目录启动。
- 修改已有用户配置前，审阅差异和备份权限。Docs MCP 可按 [实施计划](CODEX_SETUP_PLAN.md)撤销新增段，并复查 TOML 和枚举。恢复全量备份前先核对后续编辑。
- 回滚规则、Skills 或角色时，先检查变更及引用，再按授权逐项撤回。临时测试证据失效时，按记录的命令复跑。
