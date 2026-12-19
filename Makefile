PYTHON ?= python3
PY = .venv/bin/python
RUFF = .venv/bin/ruff
export PYTHONDONTWRITEBYTECODE := 1
export PYTHONUTF8 := 1

.PHONY: help setup deps check lint build test docs-init docs-latest docs-pinned sync follow-docs scope forms map impact
.PHONY: modules-init plugins-init plugins-latest plugins-pinned
help: ## 离线查看本页。直接运行 make 也只显示帮助
	@awk -F ':.*## ' 'BEGIN { print "Unifyx 命令速查（仓库根目录）" } \
		/^[a-z][a-z-]*:.*## / { printf "  make %-13s %s\n", $$1, $$2 } \
		END { print "执行检查前请先审阅组件命令。这些命令可能写入文件或联网。" }' Makefile

setup: modules-init deps ## 初始化规范、插件源码及开发环境，可能联网、写入 .venv 并暂存补建的指针
	@echo 'Ready. Use make check. Optional: make follow-docs.'

deps: ## 创建或更新 .venv，安装依赖时可能联网
	$(PYTHON) -m venv .venv
	$(PY) -m pip install --disable-pip-version-check -r requirements-dev.txt

modules-init: ## 预检并检出两个子模块，可能联网并暂存补建的指针
	$(PYTHON) tools/standards.py init

docs-init: ## 检出锁定的规范版本，可能联网并暂存补建的指针
	$(PYTHON) tools/standards.py init --module docs

docs-latest: ## 联网获取规范主线，能快进时更新子模块工作区
	$(PYTHON) tools/standards.py latest --module docs

docs-pinned: ## 将规范工作区恢复到索引锁定的版本，可能联网
	$(PYTHON) tools/standards.py pinned --module docs

plugins-init: ## 检出锁定的插件源码，可能联网并暂存补建的指针
	$(PYTHON) tools/standards.py init --module plugins

plugins-latest: ## 联网预览插件主线，不安装或启用插件
	$(PYTHON) tools/standards.py latest --module plugins

plugins-pinned: ## 将插件工作区恢复到索引锁定的版本，可能联网
	$(PYTHON) tools/standards.py pinned --module plugins

sync: ## 联网快进当前跟踪分支，再预览规范和插件主线
	UNIFYX_SYNC=1 git -c submodule.recurse=false pull --ff-only
	$(PYTHON) tools/standards.py latest

follow-docs: ## 写入本地 Git 配置，启用钩子和 git sync 别名
	$(PYTHON) tools/follow.py

forms: ## 用当前规范覆盖两份 Issue 模板和一份 PR 模板
	$(PYTHON) tools/forms.py --write

check: lint build test ## 执行全部 lint、build、test 检查

lint: ## 核对格式、静态规则、表单与组件登记
	$(PYTHON) tools/standards.py verify
	$(RUFF) format --check .
	$(RUFF) check .
	$(PY) -m tools.quality lint

build: ## 编译模板工具和测试，执行已登记的构建
	$(PY) -m compileall -q -f tools tests
	$(PY) -m tools.quality build

test: ## 运行模板、行业及已登记组件的测试
	$(PY) -m unittest discover -s tests -v
	$(PY) -m tools.quality test

scope: ## TASK=../task.toml BASE=起点40位SHA  按仓库外任务单核对改动范围
	@test -n "$$TASK" && test -n "$$BASE" || { echo 'make scope TASK=/path/task.toml BASE=<sha>'; exit 2; }
	$(PY) tools/scope.py --task "$$TASK" --base "$$BASE"

map: ## 只读输出 Mermaid 组件依赖图，加 EXAMPLE=1 查看示例
impact: ## BASE=起点40位SHA 或 FILE=相对路径  输出 JSON 影响清单，可加 EXAMPLE=1
map impact:
	@set -- $@; \
	case "$$EXAMPLE" in 1) set -- "$$@" --example ;; ""|0) ;; *) echo 'Use EXAMPLE=1' >&2; exit 2 ;; esac; \
	if [ "$@" = impact ]; then \
		if [ -n "$$FILE" ]; then set -- "$$@" "--path=$$FILE"; fi; \
		if [ -n "$$BASE" ]; then set -- "$$@" "--base=$$BASE"; fi; \
	fi; \
	"$(PYTHON)" -B -m tools.impact "$$@"
