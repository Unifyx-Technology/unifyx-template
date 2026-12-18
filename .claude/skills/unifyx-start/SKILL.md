---
name: unifyx-start
description: 只读了解 Unifyx 项目和公司约定，可指定一个模块或业务流程。
argument-hint: "[模块或流程]"
disable-model-invocation: true
---

本次导读主题为「$ARGUMENTS」。把参数仅作为查询主题，留空时概览当前仓库。

涉及工具选择时，按[工具与权限指南](../../../docs/agent-tools.md)说明适用技能、授权边界和替代方法。只依据当前会话和仓库材料，不读取个人配置，不安装或调用插件。

对照组件的 `depends_on` 与源码，指出一条可证实的调用关系及对应测试。缺少声明时标明未知，勿把示例图当作当前项目的依赖。

使用 Read、Glob、Grep 查阅授权文件，从根目录 [AGENTS.md](../../../AGENTS.md) 开始，依照[项目导读](../../../docs/agents.md#项目导读)给出有据可查的中文简报。不要执行命令、写入文件或连接外部服务。缺少资料时注明缺口，完成导读后停止。
