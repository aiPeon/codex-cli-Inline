# codex-cli-Inline

把 [Codex-Inline](https://github.com/aiPeon/Codex-Inline) 的核心用量指标放进 WSL 下的 Codex CLI。输入框下方常驻一行，左侧显示当前模型、推理强度和原生会话名，右侧显示用量。

```text
gpt-5.6-sol high │ 修复搜索分页                    ◉32% ⚡94.6% Σ1.28M ◷5h82% 2h36m ▣7d65% 3d12h
```

窗口变窄时先隐藏标题和倒计时，必要时再缩短模型信息。

```text
gpt-5.6-sol high                  ◉32% ⚡94.6% Σ1.28M ◷5h82% ▣7d65%
```

| 标记 | 含义 |
| --- | --- |
| ◉ | 当前上下文已用比例 |
| ⚡ | 会话累计缓存读取量占累计输入量的比例 |
| Σ | 会话累计输入（含缓存）与输出 token 总量 |
| ◷5h | 5 小时订阅额度剩余比例及重置倒计时 |
| ▣7d | 每周订阅额度剩余比例及重置倒计时 |

上下文可用空间或额度剩余不超过 25% 时显示黄色，不超过 10% 时显示红色。暂无数据时显示 `—`。会话命名沿用 CLI 自带的 Luna 功能，插件不调用模型或改写标题。

## 安装

在 WSL2 和 Codex CLI 0.180.0 上验证。需要 Python 3.8+ 和支持 MCP 自定义状态栏的 Codex CLI，无第三方 Python 依赖。适合使用 ChatGPT 订阅登录的用户。

以下示例假设订阅环境已有独立的 `~/.codex-openai`。请选用实际的订阅配置目录。插件按 `CODEX_HOME` 隔离，同一目录下的所有启动入口都会加载它，其他目录保持原样。

```bash
git clone https://github.com/aiPeon/codex-cli-Inline.git
cd codex-cli-Inline
target="$HOME/.codex-openai"
mkdir -p "$target/inline"
install -m 644 footer.py "$target/inline/footer.py"
realpath "$target/inline/footer.py"
```

备份该目录的 `config.toml`，再合并以下配置。将示例脚本路径替换为上一步打印的绝对路径。若已有 `[tui]`，只添加或更新其中的 `status_line_provider`。已有同名 MCP 服务时，请为下面两处 `inline` 选用相同的新名称。

```toml
[tui]
status_line_provider = { server = "inline", tool = "statusline" }

[mcp_servers.inline]
command = "/usr/bin/python3"
args = ["-I", "-u", "/home/example/.codex-openai/inline/footer.py"]
```

重新启动订阅环境。可使用原来的启动命令，或在 WSL 中运行以下命令。

```bash
CODEX_HOME="$target" codex
```

如果没有显示，使用 `/statusline` 检查提供程序 **Codex Inline**，并确认 Python 和脚本路径正确。新会话可能需要等待首轮用量和额度数据。

## 工作方式与限制

- 通过本地 stdio MCP 接收 CLI 提供的当前会话快照。插件不联网，不读取会话正文或密钥，不写入统计日志。
- 保留共享后台服务。快照未提供终端宽度时，插件通过 Linux 的 `/proc` 查看当前用户的 Codex 进程名及打开的文件路径，读取对应终端的列数。多个窗口共用配置时按最窄窗口排版，无法确定时按 80 列估算。极窄窗口或特殊字体可能截断内容。
- 额度取自 CLI 的 Codex 订阅窗口。独立 API 供应商通常不提供这两项数据。
- MCP 通信部分改编自 Codex CLI 随附的 `create-statusline/assets/statusline.py` 示例。

## 测试与卸载

在仓库目录运行 `python3 -m unittest -v`。测试使用模拟快照，无需登录。

卸载时恢复原来的 `status_line_provider` 设置，移除本次添加的 MCP 配置和复制的 `footer.py`，重新启动 CLI 即可。
