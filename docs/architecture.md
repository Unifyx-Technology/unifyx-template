# 架构与接入

按[公司仓库结构](unifyx-docs/工程规范/仓库结构.md)选择首个组件。用下表记录项目决策，按[场景验收](unifyx-docs/工程规范/场景验收.md)选取验证方法，结果写入[交付记录](delivery.md)。

## 项目设计

| 关注点 | 项目记录 |
| --- | --- |
| 关键路径 | [验收编号 → 入口 → 契约 → 组件 → 数据或外部服务] |
| 边界 | [维护方、公开接口、数据归属、权限及事务范围] |
| 运行条件 | [工具链、依赖版本、配置示例、启动和测试命令] |
| 失败与恢复 | [异常行为、重试边界、降级、停止条件和恢复验证] |
| 重要取舍 | [方案、依据和复核条件](references.md) |

## 项目首次接入

在 [unifyx.toml](../unifyx.toml) 启用项目模式。下面以具有 `Makefile` 的订单服务为例。替换负责人、台账与命令，行业项目保留原 `profile`。

```toml
mode = "project"
profile = "base"
owner = "@org/orders-team"
register = "Lark 项目台账条目标识"

[[component]]
path = "services/orders"
depends_on = []
report = "build/junit.xml"
lint = ["make", "lint"]
build = ["make", "build"]
test = ["make", "test"]
```

1. 在 `apps/`、`services/`、`packages/` 或 `infra/` 下按 `目录/组件` 登记每个组件。组件内遵循框架惯例，放置源码、测试、依赖清单和锁文件。仓库根用于工程工具，不能直接放置 `src/`、`package.json`、`go.work` 或 `Cargo.toml`。
2. 按[语言规范](unifyx-docs/编码规范)配置格式检查、构建验证和回归测试，让空测试集报错。CI 固定工具版本、依赖和安装步骤。工程工具使用的 Python 不限制业务语言。
3. 核对命令后在隔离环境运行 `make check`。每条命令按参数数组在组件目录执行，限时 600 秒。分别验证格式、构建和测试错误能使对应检查失败，恢复后重跑。更新 [AGENTS.md](../AGENTS.md) 的代码地图与验证入口。
4. 用[任务单](../examples/task.toml)限定当次授权。组件登记和文件类型检查只能确认结构，评审时还需确认工具目录未混入产品代码、检查命令有效且用例覆盖实际风险。

[结构检查](../tools/layout.py)要求保留公共入口。`docs/` 接受 Markdown、图表、常用图片和 PDF，`examples/` 接受 Markdown、TOML、JSON 和 YAML，`prompts/` 只放 Markdown。规范子模块单独维护。

为每个组件登记测试报告路径，追加一份[本期交付登记](../examples/delivery.toml)。按[验收与交接](delivery.md)替换示例中的组件、用例和确认依据，执行 `make doctor`。

## 组件依赖与变更影响

在 [unifyx.toml](../unifyx.toml) 的 `[[component]]` 用 `depends_on` 列出直接依赖的组件路径。明确没有仓内依赖时写 `depends_on = []`。省略该字段表示尚未核实。CI 拒绝指向未知组件、自身或重复目标的声明。

下面是[合成示例](../examples/impact.toml)。箭头从调用方指向依赖。管理端调用订单服务，订单服务依赖订单契约。修改契约时沿箭头反向核对两个调用方。

```mermaid
flowchart LR
    c0["apps/console"] --> c1["services/orders"] --> c2["packages/contracts"]
```

在仓库根目录执行以下命令即可复现。去掉 `EXAMPLE=1` 查询当前项目。

```sh
make map EXAMPLE=1
make impact EXAMPLE=1 FILE=packages/contracts/order.json
```

| 返回字段 | 本例结果与用途 |
| --- | --- |
| `direct` | 直接修改 `packages/contracts`，先验证契约兼容性 |
| `dependents` | 复查 `services/orders` 的输入校验及 `apps/console` 的失败提示 |
| `unmapped`、`undeclared` | 分别列出未归入组件的路径和未声明依赖的组件。本例均为空 |
| `full_review` | 本例为 `false`。组件未登记、变更无法归属或声明不完整时，按全项目复核 |

开发前记录起点提交。开发后在根目录用 `make impact BASE="$BASE"` 查询本次差异，`BASE` 填任务开始时的完整提交号。单文件查询可用 `make impact FILE=相对路径`。两种查询均不执行组件命令。

图来自声明，无法自动发现动态路由、共享表、消息订阅或仓外调用。对照源码、接口清单和目标环境复核，依赖变化与代码一同提交。影响分析用于确定优先复测的路径，所有变更仍须核对授权范围并运行 `make check`。

## 如何增加行业模板

从通用模板派生，保留共同的 Git 祖先。将 `profile` 设为同名目录，名称以小写字母开头，仅含小写字母、数字或连字符。目录内提供 `README.md`、`AGENTS.md`、`CHECKLIST.md` 和 `tests/test_*.py`。行业目录仅放 Markdown 和 `tests/` 下的 Python 契约测试，产品实现按通用组件结构登记。运行 `make forms` 更新 Issue 与 PR 模板，再用 `make check` 验证通用检查和行业契约。行业规则只能增加约束。
