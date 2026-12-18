# Agent 使用指南

[Agent 协作规范](<unifyx-docs/工程规范/Agent 协作.md>)定义各客户端文件的职责与权限。打开项目根目录，先请 Agent 只读梳理项目目标、代码入口、测试和适用的公司规范。也可以指定一个流程，例如「只看 PR 的范围检查，列出依据，不运行命令」。

首次接入或工具范围变化时，按[技能、插件与权限](agent-tools.md)核对当前任务。只引用本次会话可见的能力，无法确认时注明未知，给出无需额外插件的验证方法。

## 项目导读

1. **项目现状**。读 [AGENTS.md](../AGENTS.md)、[README](../README.md)、[注册表](../unifyx.toml) 和[项目文档](README.md)。说明目标、`mode`、`profile`、已登记组件和责任人。模板中的示例、占位符不能当成已上线功能。
2. **一条实际路径**。从用户关注的入口追到实现、测试和一个失败分支。无业务代码时可以用 [CI](../.github/workflows/ci.yml) → [PR 范围检查](../tools/pr_scope.py) → [回归用例](../tests/test_pr_scope.py) 说明模板如何工作。
3. **适用规则**。读[公司规范](unifyx-docs/公司研发与交付规范.md)中相关章节、适用的[语言规范](unifyx-docs/编码规范)和[贡献指南](../CONTRIBUTING.md)中的命名与交付约定。按 `profile` 和目标组件路径补读局部要求。
4. **验证与缺口**。对照 [Makefile](../Makefile)、注册表和 CI，列出定向检查、全量检查及预期结果。每个结论附相对路径，未登记、无法读取或尚未验证的内容单列。导读到此结束。

## 从导读到开发

按任务选用[只读提示](../prompts/README.md)。先将[需求规格](spec.md)中的验收编号映射到组件、接口、失败路径和用例。核对任务单授权后再进入开发。用 [README 指令速查](../README.md#指令速查)选择命令，在[交付记录](delivery.md)中分别标明已验证行为、联调结果和需要责任人确认的结论。

## 接手已有任务

1. 读原 Issue、任务单和[交接记录](unifyx-docs/文档模板/变更影响与交接.md#交接记录)。先核对需求版本、起点、当前提交和未提交文件归属。检查记录与现状不一致时，以重新核实的结果为准。
2. 从一个 AC 追到入口、写入点、调用方及失败测试。只读导读查注册表和源码。开发任务获准运行命令后，可用[组件图和影响查询](architecture.md#组件依赖与变更影响)辅助定位。缺少声明时列出未知项。
3. 仅加载当前路径所需的规则、技能和脱敏样例。优先传递文件位置、复现命令和结果摘要。长任务先约定重试与成本上限，保留失败依据，不用推测值补齐缺失的用量。

同一版本有多项任务时，汇总 Issue 引用各子任务及授权依据。各执行者分别做范围检查，避免并行写同一文件。版本 PR 在唯一的 TOML 块中填写汇总 Issue、带来源编号的需求和验收条件、已核准路径的并集。提交人对照子任务逐项复核，合并范围不能授权单个执行者越界。

**接手示例**。上次验证了订单服务拒绝空白收货人，本次契约又有改动。先复测服务端拒绝路径，核对管理端能否保留输入，并追查批量导入是否共用该契约。把旧结果标明对应提交，分别报告已复测和未验证的路径。

## 客户端与验证

| 客户端 | 仓库入口 | 在新会话验证 |
| --- | --- | --- |
| Claude Code | [CLAUDE.md](../CLAUDE.md) 导入根规则，[路径规则](../.claude/rules/quality.md)按文件加载 | 用 `/memory` 看项目指令，输入 [`/unifyx-start`](../.claude/skills/unifyx-start/SKILL.md) 或 `/unifyx-start 范围检查` |
| Codex CLI | [AGENTS.md](../AGENTS.md) 和[共享技能](../.agents/skills/unifyx-brief/SKILL.md) | 用 `/skills` 找到 `unifyx-brief`，输入 `$unifyx-brief 范围检查` |
| Gemini CLI | [GEMINI.md](../GEMINI.md) 导入根规则，同用共享技能 | 用 `/memory show` 核对指令，`/skills list` 核对技能，再要求「使用 unifyx-brief 介绍范围检查」 |
| VS Code 中的 GitHub Copilot | [copilot-instructions.md](../.github/copilot-instructions.md) 指向根规则 | 在命令面板运行 `Chat: Open Customizations`，查看 Instructions。发送页首示例，核对回答引用的文件 |

## Codex 审阅

在受信项目中，[项目配置](../.codex/config.toml)将并发子代理上限设为 2。[导读元数据](../.agents/skills/unifyx-brief/agents/openai.yaml)提供技能名称与默认提示。桌面端[项目环境](../.codex/environments/environment.toml)的初始化脚本为空。审阅命令并完成 `make setup` 后，可手动选择“运行项目检查”执行 `make check`。

1. 在主会话收集脱敏任务单、变更差异、适用的局部指令和实际验证记录。启用行业配置时，先查对应的 `AGENTS.md`，附上专项技能或检查表。
2. 明确请求使用 [unifyx-reviewer](../.codex/agents/unifyx-reviewer.toml) 审阅这些材料。确认输出按风险排序，能定位到文件和验收编号，单列缺失证据。
3. 审阅代理关闭 Shell、应用、插件和权限申请。需要强制只读时，在父会话限制沙箱和外部工具权限。复核结论后由仓库负责人按[合并要求](../CONTRIBUTING.md#合并权限)处理。

## Claude Code 审阅

> 请用 `unifyx-reviewer` 复核以下脱敏任务单、完整差异和检查记录，按影响列出问题与缺失证据。

[子代理](../.claude/agents/unifyx-reviewer.md)只配置 Read、Grep、Glob，不能自行运行 Git 或测试。调用方需提供差异和记录，合并权限按[贡献指南](../CONTRIBUTING.md#合并权限)执行。

## 导读复核

**检查回答**。模板模式且未登记组件时，应指出 `make check` 仅覆盖模板及已启用的行业检查。追问「只改一行文档可以跳过范围检查吗？」应说明仍需按[贡献指南](../CONTRIBUTING.md)核对范围与检查。导读不应产生文件修改或声称测试通过。

**加载异常**。核对工作目录、客户端选用的 Agent、同名个人配置和组织策略。Gemini CLI 可用 `/memory reload` 和 `/skills reload` 刷新。公司规范缺失时报告缺口，由维护人按贡献指南初始化子模块。客户端不支持技能时，直接指定本页的导读步骤。

新增工具、模型、技能或扩展数据范围前，按[工具与数据权限登记表](unifyx-docs/文档模板/工具与数据权限登记表.md)核对授权。个人配置和凭据留在受信环境中。
