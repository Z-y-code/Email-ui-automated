# Codex 工作流接入状态

项目目标是让现有 Email UI 自动化项目复用全局 Codex 规则、Skills、MCP 和专业角色，同时保留项目的人工业务实现流程。

- **Phase 1** · PASSED。已确认 VS Code 应用和 Codex 扩展存在，随附 CLI 可返回版本。新会话加载留待验收。
- **Phase 2** · PASSED。完成目标项目与本机配置调查，用户已确认计划，基线记录见本目录。
- **Phase 3** · PASSED。两级规则加载通过，六种模式理解检查与隔离行为演练完成。
- **Phase 4** · PASSED。八个用户级 Skills 已安装，格式和跨目录发现通过，当前会话显式接入检查完成。
- **Phase 5** · PASSED。已确认并追加 Docs MCP，现有 TOML 内容完整，CLI 枚举成功，公开 MCP 协议查询通过。
- **Phase 6** · PASSED。三个角色已配置并完成独立只读验证，Worktree 隔离通过。
- **Phase 7** · PASSED。隔离副本语法检查 47 个文件，单元 84、模块 11、本地 Chromium 6 均通过。预设失败返回 1。
- **Phase 8** · PASSED。使用说明已建立，隔离项目复用与新会话 RESUME 通过。
- **Phase 10** · PENDING。等待授权进行完整验收。
- **Phase 9** · BLOCKED。现有 CI 定义的本地检查通过，模拟 Webhook 6 个场景通过。远程 CI 验收缺少授权目标，真实飞书投递需另行授权。

最近实际验证为 2026-12-03，详见实施计划的 Phase 7 记录。项目虚拟环境 pip check 通过。Phase 2 未执行 pytest 或浏览器验证。后续用户级写入须满足会话权限，修改已有配置须先提供差异并取得独立确认。

Phase 3 静态核对通过。扩展随附 CLI 的 codex debug prompt-input 使用临时 CODEX_HOME 和实际项目根目录检测，确认两级规则同时进入上下文且全局规则排在项目规则之前。活跃会话已收到全局规则。用户回传的 VS Code 新会话结果识别了两级规则、目录优先级，以及 PLAN、AUTO、LEARN、DEBUG、REVIEW、RESUME 的行为约定，并正确说明本项目由用户手写业务代码、AUTO 限于授权的工作流配置、文档与验证。

Phase 4 简单自然语言任务回传结果正确，直接定位 README.md 第 20 行「一键执行」的脚本入口和第 121 行「调试与验证」的 pytest 入口。回传内容未包含界面的技能调用信息。当前会话已显式读取并执行 project-bootstrap，只读核对规则、验证入口、CI、MCP 和自定义角色。Phase 8 已完成，完整验收待授权。VS Code 技能选择器交互、自然语言自动匹配和新项目端到端接入留待 Phase 10。

- [实施计划](CODEX_SETUP_PLAN.md)
- [环境基线](ENVIRONMENT.md)
- [工作流使用说明](CODEX_USAGE.md)
- [业务开发计划与架构](PLAN.md)
- [业务验证与遗留事项](ai-context.md)
- [项目开发约束](ai-development-guide.md)
