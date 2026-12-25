<p align="left">
  <strong>切换语言：</strong>
  <a href="README.md"><kbd>🇬🇧 en</kbd></a>
  <a href="README.id.md"><kbd>🇮🇩 id</kbd></a>
  <a href="README.zh.md"><kbd>🇨🇳 zh</kbd></a>
  <a href="README.ja.md"><kbd>🇯🇵 ja</kbd></a>
  <a href="README.ar.md"><kbd>🇸🇦 ar</kbd></a>
</p>

# Better Align for Zed（简体中文）

适用于 **Zed 编辑器** 的代码、运算符、分隔符及行尾注释垂直对齐扩展。

## 在 Zed 中的工作原理

本扩展以轻量级本地语言服务器（`better-align-lsp`）的形式运行，支持 Zed 中 50 多种语言，并提供以下功能：

1. **代码操作（`textDocument/codeAction`）**：
   - **Better Align: Align** — 自动识别光标所在代码块（或当前选区），对齐运算符（`=`、`+=`、`:=`、`:`、`=>`、`->`、`<-`、`from`、`,`）以及行尾注释。
   - **Better Align: Align Comments Only** — 仅对齐行尾注释（`//`、`#`、`--`、`;`、`%`、`/* ... */`），不修改代码本身。
   - **Better Align: Align by '...'** — 按光标附近检测到的特定分隔符进行对齐（包括 `,` 多列及 Markdown `|` 表格）。
2. **范围格式化（`textDocument/rangeFormatting`）**：
   - 支持 Zed 内置的 **`editor: format selections`** 操作，可在 `keymap.json` 中绑定快捷键（例如 `alt-a`）。
   - 默认禁用整文件格式化（`enableDocumentFormatting: false`），避免影响 `format_on_save`。

## 主要特性

- **智能代码块识别**：无需手动选中多行，只需将光标放在代码块内即可自动识别范围。
- **多语言支持**：支持 TypeScript、JavaScript、Python、Rust、Go、PHP、C/C++、Java、JSON、YAML、TOML、SQL、Lua、Markdown 等。
- **字符串与生命周期感知**：自动忽略引号字符串（`"..."`、`'`...`'`、`` `...` ``）和 Rust 生命周期（`'a`、`'static`）内的符号，并准确区分 `:` 与 `::`/`:=` 以及 `=` 与 `==`/`===`/`!=`/`<=`/`>=`。
- **CJK / 全角字符宽度支持**：精准计算中日韩全角字符与制表符的等宽显示列宽。
- **100% 离线运行**：无任何网络请求或遥测数据。

## 前置要求

1. 已安装 **Rust 工具链（`rustup`）** 及 `wasm32-wasip2` 编译目标（Zed 安装开发扩展时会自动编译）：
   ```bash
   rustup target add wasm32-wasip2
   ```
2. 系统 `PATH` 中可用 **Python 3**（`python3`）。

## 在 Zed 中安装

### 从扩展市场安装（发布后）
1. 打开 Zed，进入扩展页面（`Ctrl+Shift+P` / `Cmd+Shift+P` -> **`zed: extensions`**）。
2. 搜索 **Better Align** 并点击 **Install**。

### 作为开发扩展安装（本地）
1. 克隆本仓库：
   ```bash
   git clone https://github.com/naufaliksham/better-align.git
   ```
2. 打开 Zed，打开命令面板（`Ctrl+Shift+P` / `Cmd+Shift+P`）并执行 **`zed: install dev extension`**。
3. 选择克隆后的 `better-align` 目录。
4. 打开代码文件后，按 **`Alt+Enter`** / **`Ctrl+.`**（macOS 为 `Cmd+.`）即可打开 `Better Align` 代码操作菜单。

## 快捷键配置（`keymap.json`）

打开 **`zed: open keymap`** 并添加如下快捷键配置，使用 `Alt+A` 对齐选区：

```json
[
  {
    "context": "Editor",
    "bindings": {
      "alt-a": "editor::FormatSelections",
      "alt-shift-a": "editor::ToggleCodeActions"
    }
  }
]
```

> **提示：** 如果某语言的主 LSP 也提供了 `rangeFormatting`（例如 `vtsls`、`rust-analyzer`），建议使用 **Code Actions**（`editor::ToggleCodeActions`），以确保随时调用 `Better Align` 而不与主格式化器冲突。

## 配置说明（`settings.json`）

在 Zed 的 `settings.json` 中通过 `lsp` 字段配置 Better Align：

```json
{
  "lsp": {
    "better-align-lsp": {
      "settings": {
        "surroundSpace": {
          "colon": [0, 1],
          "assignment": [1, 1],
          "arrow": [1, 1],
          "comment": 2,
          "from": [1, 1],
          "comma": [0, 1]
        },
        "operatorPadding": "right",
        "indentBase": "firstline",
        "alignFirstWord": false,
        "alignComments": true,
        "enableRangeFormatting": true,
        "enableDocumentFormatting": false
      }
    }
  }
}
```

配置项说明：
- **`surroundSpace`**：运算符两侧的空格数 `[左侧空格, 右侧空格]`。例如 `"colon": [-1, 1]` 会将 `:` 紧贴左侧标识符，并在右侧对齐值。
- **`operatorPadding`**：对齐不同长度运算符（如 `=` 与 `+=`）时的填充方向，可选 `"right"` 或 `"left"`。
- **`indentBase`**：基准缩进策略，可选 `"firstline"`、`"activeline"` 或 `"dontchange"`。
- **`alignFirstWord`**：设为 `true` 时，同时对齐带类型声明中的第二个单词（例如 `int a = 1` 与 `string longName = "x"`）。
- **`alignComments`**：设为 `true` 时，在对齐运算符后继续对齐行尾注释。

## 运行测试

```bash
python3 tests/test_better_align.py
```
