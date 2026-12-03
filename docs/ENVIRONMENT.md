# 本机环境基线

检查日期为 2026-12-03，目标项目为 Email-ui-automated。

| 项目 | 结果 |
| --- | --- |
| 系统 | macOS 14.2（23C64），arm64，zsh，已安装 Xcode Command Line Tools |
| 通用工具 | Git 2.53.0、Homebrew 7.0.16、Node.js 24.16.0、npm 11.13.0，uv 和 gh 未在 PATH 中找到 |
| 编辑器 | VS Code 1.146.0，应用包内有 code 启动脚本，PATH 未暴露该命令 |
| Codex | 当前 PATH 命中 VS Code 扩展 26.1123.101703 随附的 codex-cli 0.173.0-alpha.4.1。常见位置未发现独立 CLI。版本查询返回沙盒内不能建立 PATH 别名的警告 |
| Python | 系统 Python 3.14.6，项目 .venv Python 3.10.20、pip 26.0.1，依赖由 requirements.txt 固定 |
| 已装依赖 | pytest 8.2.2、Playwright 1.45.1、allure-pytest 2.13.5，以及 xdist 3.6.1、timeout 2.3.1、rerunfailures 14.0 |
| 可选能力 | 未安装 Ruff、pytest-cov、pytest-playwright。项目自有 Playwright fixtures。发现 Chromium 1124 和 FFMPEG 1009 缓存，以及项目内 Java 和 Allure 启动器 |
| Git 与 CI | 本目录及父级无可识别 Git 仓库。已有 GitHub Actions、复用 Action 和 Jenkinsfile，远程验收待执行 |

使用 sw_vers、uname -m、xcode-select -p、工具版本命令、Git 状态与 worktree 检查、Python 包元数据和 tomllib 读取配置结构。未输出认证配置或环境变量值。

用户级 config.toml 可解析，已有 node_repl MCP、插件、市场和桌面配置。当前 shell 未设置 CODEX_HOME。未发现用户级 AGENTS.md、AGENTS.override.md、自定义 Agent 目录或 ~/.agents/skills/。系统 Skills 已存在。项目当前无 AGENTS.md、.codex/ 或 .agents/。

## 项目执行入口

- 依赖检查：`.venv/bin/python -B -m pip --disable-pip-version-check check`。本次实际执行，结果为 No broken requirements found。
- 快速检查：`.venv/bin/python scripts/run_tests.py --mode unit --skip-report --no-notify`。
- 模块检查：复用 run_tests.py 的 --tests 及已有筛选参数，选择对应模式。
- 本地 UI 回归：`.venv/bin/python scripts/run_tests.py --mode local --env test --workers 2 --no-notify`。
- 真实站点与通知执行条件见 README.md。Phase 2 只读调查期间未运行 pytest、浏览器、远程 CI 或飞书。
