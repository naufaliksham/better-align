<p align="left">
  <strong>言語を切り替え:</strong>
  <a href="README.md"><kbd>🇬🇧 en</kbd></a>
  <a href="README.id.md"><kbd>🇮🇩 id</kbd></a>
  <a href="README.zh.md"><kbd>🇨🇳 zh</kbd></a>
  <a href="README.ja.md"><kbd>🇯🇵 ja</kbd></a>
  <a href="README.ar.md"><kbd>🇸🇦 ar</kbd></a>
</p>

# Better Align for Zed（日本語）

**Zed Editor** 向けのコード・演算子・区切り文字・行末コメントの縦揃え拡張機能です。

## Zed での仕組み

この拡張機能は軽量なローカル Language Server（`better-align-lsp`）として動作し、Zed の 50 以上の言語で以下の機能を提供します：

1. **Code Actions（`textDocument/codeAction`）**：
   - **Better Align: Align** — カーソル位置のブロック（または選択範囲）を自動検出し、演算子（`=`、`+=`、`:=`、`:`、`=>`、`->`、`<-`、`from`、`,`）と行末コメントを揃えます。
   - **Better Align: Align Comments Only** — コードを変更せずに行末コメント（`//`、`#`、`--`、`;`、`%`、`/* ... */`）のみを揃えます。
   - **Better Align: Align by '...'** — カーソル周辺で検出された特定の区切り文字（`,` の複数列や Markdown の `|` テーブルを含む）で揃えます。
2. **Range Formatting（`textDocument/rangeFormatting`）**：
   - Zed 標準の **`editor: format selections`** アクションに対応しており、`keymap.json` で `alt-a` などのショートカットを割り当てられます。
   - ファイル全体のフォーマットはデフォルトで無効（`enableDocumentFormatting: false`）のため、`format_on_save` を妨げません。

## 主な機能

- **スマートブロック検出**：複数行を手動選択しなくても、ブロック内の任意の行にカーソルを置くだけで対象範囲を自動判定します。
- **多言語対応**：TypeScript、JavaScript、Python、Rust、Go、PHP、C/C++、Java、JSON、YAML、TOML、SQL、Lua、Markdown などに対応。
- **文字列・ライフタイム認識**：クォート文字列（`"..."`、`'`...`'`、`` `...` ``）や Rust のライフタイム（`'a`、`'static`）内の記号を無視し、`:` と `::`/`:=`、`=` と `==`/`===`/`!=`/`<=`/`>=` を正確に区別します。
- **CJK / 全角文字幅対応**：日本語・中国語・韓国語などの全角文字やタブの等幅表示幅を正確に計算します。
- **完全オフライン**：ネットワーク通信やテレメトリは一切行いません。

## 前提条件

1. `wasm32-wasip2` ターゲットを含む **Rust ツールチェーン（`rustup`）**（Zed が開発用拡張機能をビルドするために使用します）：
   ```bash
   rustup target add wasm32-wasip2
   ```
2. `PATH` に **Python 3**（`python3`）が含まれていること。

## Zed へのインストール

### Extensions からインストール（公開後）
1. Zed を開き、Extensions 画面（`Ctrl+Shift+P` / `Cmd+Shift+P` -> **`zed: extensions`**）を開きます。
2. **Better Align** を検索して **Install** をクリックします。

### Dev Extension としてインストール（ローカル）
1. このリポジトリをクローンします：
   ```bash
   git clone https://github.com/naufaliksham/better-align.git
   ```
2. Zed を開き、コマンドパレット（`Ctrl+Shift+P` / `Cmd+Shift+P`）から **`zed: install dev extension`** を実行します。
3. クローンした `better-align` フォルダを選択します。
4. コードファイルを開き、**`Alt+Enter`** / **`Ctrl+.`**（macOS は `Cmd+.`）を押すと `Better Align` の Code Actions メニューが表示されます。

## キーバインド設定（`keymap.json`）

**`zed: open keymap`** を開き、次のように `Alt+A` で選択範囲を整列する設定を追加できます：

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

> **補足：** 使用中の言語のメイン LSP も `rangeFormatting` を提供している場合（`vtsls`、`rust-analyzer` など）、**Code Actions**（`editor::ToggleCodeActions`）を使うとメインのフォーマッタと競合せず確実に `Better Align` を実行できます。

## 設定（`settings.json`）

Zed の `settings.json` 内の `lsp` ブロックで Better Align の設定を行えます：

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

設定項目の説明：
- **`surroundSpace`**：演算子の前後の空白数 `[左スペース, 右スペース]`。`"colon": [-1, 1]` のように負の値を指定すると `:` を左側のトークンに密着させ、右側の値を揃えます。
- **`operatorPadding`**：長さの異なる演算子（`=` と `+=` など）を揃える際のパディング位置（`"right"` または `"left"`）。
- **`indentBase`**：基準インデントの扱い（`"firstline"`、`"activeline"`、`"dontchange"`）。
- **`alignFirstWord`**：`true` にすると型付き宣言などの 2 語目も揃えます（例：`int a = 1` と `string longName = "x"`）。
- **`alignComments`**：`true` にすると演算子の整列後に行末コメントも揃えます。

## テストの実行

```bash
python3 tests/test_better_align.py
```
