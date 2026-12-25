<p align="left">
  <strong>Change Language:</strong>
  <a href="README.md"><kbd>🇬🇧 en</kbd></a>
  <a href="README.id.md"><kbd>🇮🇩 id</kbd></a>
  <a href="README.zh.md"><kbd>🇨🇳 zh</kbd></a>
  <a href="README.ja.md"><kbd>🇯🇵 ja</kbd></a>
  <a href="README.ar.md"><kbd>🇸🇦 ar</kbd></a>
</p>

# Better Align for Zed

Vertical code, operator, delimiter, and trailing comment alignment extension for **Zed Editor**.

## How It Works in Zed

This extension runs as a lightweight local Language Server (`better-align-lsp`) integrated across 50+ languages in Zed through:

1. **Code Actions (`textDocument/codeAction`)**:
   - **Better Align: Align** — Automatically detects the block around the cursor (or active selection) and aligns operators (`=`, `+=`, `:=`, `:`, `=>`, `->`, `<-`, `from`, `,`) along with trailing comments.
   - **Better Align: Align Comments Only** — Aligns trailing inline comments (`//`, `#`, `--`, `;`, `%`, `/* ... */`) without altering code.
   - **Better Align: Align by '...'** — Aligns specifically by a detected delimiter near the cursor (including `,` columns and Markdown `|` tables).
2. **Range Formatting (`textDocument/rangeFormatting`)**:
   - Supports Zed's built-in **`editor: format selections`** action so you can bind a keyboard shortcut such as `alt-a` in `keymap.json`.
   - Full-document formatting is disabled by default (`enableDocumentFormatting: false`) so it does not interfere with `format_on_save`.

## Features

- **Smart Block Detection**: Place your cursor anywhere inside a block without manually selecting lines.
- **Multi-Language Support**: Works across TypeScript, JavaScript, Python, Rust, Go, PHP, C/C++, Java, JSON, YAML, TOML, SQL, Lua, Markdown, and many more.
- **String & Lifetime Aware**: Ignores operators and comment markers inside quoted strings (`"..."`, `'...'`, `` `...` ``) and Rust lifetimes (`'a`, `'static`), and distinguishes `:` from `::`/`:=` and `=` from `==`/`===`/`!=`/`<=`/`>=`.
- **CJK / Fullwidth Visual Width**: Accurately calculates monospace column widths for CJK/fullwidth characters and tabs.
- **100% Offline**: No network requests or telemetry.

## Prerequisites

1. **Rust toolchain (`rustup`)** with the `wasm32-wasip2` target (used by Zed to compile the dev extension):
   ```bash
   rustup target add wasm32-wasip2
   ```
2. **Python 3** (`python3` available in `PATH`).

## Installing in Zed

### From Extensions (Once Published)
1. Open Zed and open the Extensions view (`Ctrl+Shift+P` / `Cmd+Shift+P` -> **`zed: extensions`**).
2. Search for **Better Align** and click **Install**.

### As a Dev Extension (Local)
1. Clone this repository:
   ```bash
   git clone https://github.com/naufaliksham/better-align.git
   ```
2. Open Zed, open the Command Palette (`Ctrl+Shift+P` / `Cmd+Shift+P`), and run **`zed: install dev extension`**.
3. Select the cloned `better-align` directory.
4. Open a code file and press **`Alt+Enter`** / **`Ctrl+.`** (`Cmd+.` on macOS) to open the `Better Align` Code Actions menu.

## Keybindings (`keymap.json`)

Open **`zed: open keymap`** and add a binding to align selections with `Alt+A`:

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

> **Note:** If a language's primary LSP also provides `rangeFormatting` (e.g. `vtsls`, `rust-analyzer`), using **Code Actions** (`editor::ToggleCodeActions`) ensures `Better Align` actions are always available without conflicting with the primary formatter.

## Configuration (`settings.json`)

Configure Better Align options under the `lsp` block in Zed's `settings.json`:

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

Option reference:
- **`surroundSpace`**: `[leftSpaces, rightSpaces]` around operators. Negative values like `"colon": [-1, 1]` keep `:` attached to the left token and align values on the right.
- **`operatorPadding`**: `"right"` or `"left"` when aligning operators of different lengths (e.g. `=` vs `+=`).
- **`indentBase`**: `"firstline"`, `"activeline"`, or `"dontchange"`.
- **`alignFirstWord`**: `true` to also align the second word in typed declarations (e.g. `int a = 1` vs `string longName = "x"`).
- **`alignComments`**: `true` to align trailing comments after aligning operators.

## Running Tests

```bash
python3 tests/test_better_align.py
```
