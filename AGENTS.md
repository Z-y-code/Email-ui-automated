# Email UI 自动化项目规则

使用 Python 3.10、Playwright、pytest 和 Allure，覆盖邮件 Web UI 的多环境、多账号测试、失败取证与报告。以根目录为工作目录，使用 `.venv/bin/python` 和 `requirements.txt`。

## 开发约束

按 [项目开发指南](docs/ai-development-guide.md) 执行。业务代码由用户手工实现，AI 提供设计、逐文件示例、验证和审查。AUTO 限于授权的工作流配置、文档与验证。项目约束适用于本目录；目录级规则进一步约束各自子树。

- 根级 `conftest.py` 负责 pytest 参数、配置与账号参数化。`tests/conftest.py` 负责浏览器和页面生命周期及失败证据。
- 页面业务操作和显式等待封装在 `pages/` 的 POM 中，定位器集中在 `pages/locators.py`。测试通过 POM 操作页面，账号参数化复用 `pytest.mark.accounts`。
- `core/` 提供环境配置、账号、浏览器和报告。`scripts/run_tests.py` 编排 pytest、报告与通知。`notification/` 负责飞书通知。
- 凭据取自项目约定的本地配置或环境变量，日志和报告应脱敏。真实站点、远程 CI 与实际飞书投递按单独授权验证。

## 验证与状态

- 快速检查：`.venv/bin/python scripts/run_tests.py --mode unit --skip-report --no-notify`
- 本地 UI 回归：`.venv/bin/python scripts/run_tests.py --mode local --env test --workers 2 --no-notify`
- 模块检查使用对应模式与 `--tests`，真实站点执行条件见 [README](README.md)。

按变更选择相关用例，核对退出码、报告和必要的截图或 Trace。区分模拟结果和真实环境验收。实际业务进度或验证结论变化时更新 [业务计划](docs/PLAN.md) 和 [业务状态](docs/ai-context.md)。Codex 接入进度见 [工作流状态](docs/PROJECT_STATE.md)。
