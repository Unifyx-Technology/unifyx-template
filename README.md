# Unifyx 工程模板

公司项目的通用仓库结构。应用、服务、共享包和基础设施共用一套 Agent 指令、组件登记和持续集成流程。组件内部沿用语言与框架惯例。

[项目文档](docs/README.md) · [架构与接入](docs/architecture.md) · [Agent 指南](docs/agents.md) · [贡献指南](CONTRIBUTING.md) · [版本记录](https://github.com/Unifyx-Technology/unifyx-template/releases)

## 从需求开始

在新仓库中打开 Agent，直接描述业务，例如「门店要登记预约，避免同一时段重复预订」。首次对话无需安装插件或初始化子模块。

Agent 先整理一期范围和验收场景，核对关键选择。确认后按[项目流程](docs/agents.md#需求与迭代)拆分里程碑、规划实现与验证。已有项目从[交接记录](docs/agents.md#接手已有任务)继续。

## 目录与职责

| 路径 | 维护内容 |
| --- | --- |
| [apps/](apps/README.md) | Web、移动、桌面和命令行应用 |
| [services/](services/README.md) | 后端、异步任务、数据处理与模型服务 |
| [packages/](packages/README.md) | 共享库、设计系统和接口契约 |
| [infra/](infra/README.md) | 部署定义、环境编排与运维配置 |
| [docs/](docs/README.md) | [需求](docs/spec.md)、[架构](docs/architecture.md)、[交付](docs/delivery.md)与只读的[公司规范](docs/unifyx-docs) |
| [plugins/unifyx-plugins/](plugins/unifyx-plugins) | 公司必选交付流程及按需查阅的上游资料 |
| [AGENTS.md](AGENTS.md) | [客户端入口](docs/agents.md)、[研发工作流](docs/agent-tools.md#unifyx-研发工作流)、[技能与权限](docs/agent-tools.md)、[任务单](examples/task.toml)与[提示示例](prompts/README.md) |
| [.agents/skills/](.agents/skills/) · [.codex/](.codex/) | [共享技能](.agents/skills/unifyx-brief/SKILL.md)、[Codex 审阅](docs/agents.md#codex-审阅)与手动检查 |
| [tools/](tools/) · [tests/](tests/) | 工程工具及其回归测试 |

## 快速开始

选择 **Use this template** 创建仓库，克隆后在根目录使用 Git 2.42+、GNU Make 和 Python 3.13。以下以新项目的首个版本为例。

```sh
make help
git switch -c 1.0.0
make setup
make check
```

当前为模板模式，仅验证工程基座和示例。从一个可交付组件开始，无需同时实现四类组件。接入业务前在 [unifyx.toml](unifyx.toml) 启用 `project`，登记组件及检查命令，按[初始化与迁移](CONTRIBUTING.md#初始化与迁移)核对两个子模块的指针和分支保护。

## 指令速查

| 命令 | 用途 |
| --- | --- |
| `make help` 或 `make` | 离线查看全部命令及影响 |
| `make setup` | 检出规范、插件目录和上游资料，准备开发环境。可能联网并暂存补建的指针 |
| `make status` | 离线查看项目阶段与下一步 |
| `make doctor` | 核对本地工程配置的一致性 |
| `make doctor-remote` | 只读联网核实 GitHub 仓库规则 |
| `make plugins-plan` | 查看本项目当前选择、资料入口和检出状态 |
| `make plugins` | [勾选参考资料](docs/agent-tools.md#unifyx-研发工作流)。偏好只保存在本地，不安装客户端插件 |
| `make map EXAMPLE=1` | 查看[订单示例](docs/architecture.md#组件依赖与变更影响)的依赖图 |
| `make impact EXAMPLE=1 FILE=packages/contracts/order.json` | 查询契约调用方。去掉 `EXAMPLE=1` 查询当前项目 |
| `make scope TASK=../task.toml BASE=起点SHA` | 按任务单和起点完整提交号检查变更范围 |
| `make check` | 执行目录检查、lint、build 和 test，包括已登记组件的命令 |
| `make release-check RECORD=仓外路径` | 复核[发布证据](docs/delivery.md)，不执行发布 |

## 模板开发人员

| 开发者 |
| --- |
| [@Pineapple274](https://github.com/Pineapple274) |
| [OpenAI Codex (@codex)](https://github.com/codex) |

[协作署名](CONTRIBUTING.md#协作开发者) · [安全报告](SECURITY.md) · [Apache-2.0](LICENSE)
