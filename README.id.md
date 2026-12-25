<p align="left">
  <strong>Ganti Bahasa:</strong>
  <a href="README.md"><kbd>🇬🇧 en</kbd></a>
  <a href="README.id.md"><kbd>🇮🇩 id</kbd></a>
  <a href="README.zh.md"><kbd>🇨🇳 zh</kbd></a>
  <a href="README.ja.md"><kbd>🇯🇵 ja</kbd></a>
  <a href="README.ar.md"><kbd>🇸🇦 ar</kbd></a>
</p>

# Better Align untuk Zed

Ekstensi alignment kode, operator, delimiter, dan trailing comment secara vertikal untuk **Zed Editor**.

## Cara Kerja di Zed

Ekstensi ini berjalan sebagai Language Server lokal (`better-align-lsp`) yang terintegrasi ke 50+ bahasa di Zed melalui:

1. **Code Actions (`textDocument/codeAction`)**:
   - **Better Align: Align** — Deteksi otomatis blok di sekitar kursor (atau seleksi) lalu meratakan operator (`=`, `+=`, `:=`, `:`, `=>`, `->`, `<-`, `from`, `,`) beserta trailing comments.
   - **Better Align: Align Comments Only** — Meratakan trailing inline comments (`//`, `#`, `--`, `;`, `%`, `/* ... */`) saja tanpa mengubah kode.
   - **Better Align: Align by '...'** — Meratakan secara spesifik berdasarkan delimiter yang terdeteksi di sekitar kursor (termasuk kolom `,` dan tabel Markdown `|`).
2. **Range Formatting (`textDocument/rangeFormatting`)**:
   - Mendukung aksi bawaan Zed **`editor: format selections`** sehingga bisa dipasang ke shortcut keyboard seperti `alt-a` di `keymap.json`.
   - Formatting seluruh dokumen nonaktif secara default (`enableDocumentFormatting: false`) agar tidak mengganggu `format_on_save`.

## Fitur Utama

- **Deteksi Blok Otomatis**: Cukup letakkan kursor di dalam blok kode tanpa perlu menyeleksi baris secara manual.
- **Multi-Bahasa**: Mendukung TypeScript, JavaScript, Python, Rust, Go, PHP, C/C++, Java, JSON, YAML, TOML, SQL, Lua, Markdown, dan lainnya.
- **Sadar String & Lifetime**: Mengabaikan operator serta tanda komentar di dalam string (`"..."`, `'...'`, `` `...` ``) maupun lifetime Rust (`'a`, `'static`), serta membedakan `:` dengan `::`/`:=` dan `=` dengan `==`/`===`/`!=`/`<=`/`>=`.
- **Dukungan Lebar Visual CJK / Fullwidth**: Menghitung lebar kolom monospace secara akurat untuk karakter CJK/fullwidth dan tab.
- **100% Offline**: Tanpa permintaan jaringan atau telemetri.

## Prasyarat

1. **Rust toolchain (`rustup`)** dengan target `wasm32-wasip2` (dipakai Zed untuk mengompilasi dev extension):
   ```bash
   rustup target add wasm32-wasip2
   ```
2. **Python 3** (`python3` tersedia di `PATH`).

## Cara Memasang di Zed

### Dari Halaman Extensions (Setelah Terbit)
1. Buka Zed lalu buka halaman Extensions (`Ctrl+Shift+P` / `Cmd+Shift+P` -> **`zed: extensions`**).
2. Cari **Better Align** dan klik **Install**.

### Sebagai Dev Extension (Lokal)
1. Clone repository ini:
   ```bash
   git clone https://github.com/naufaliksham/better-align.git
   ```
2. Buka Zed, buka Command Palette (`Ctrl+Shift+P` / `Cmd+Shift+P`), lalu jalankan **`zed: install dev extension`**.
3. Pilih folder `better-align` hasil clone tersebut.
4. Buka file kode lalu tekan **`Alt+Enter`** / **`Ctrl+.`** (`Cmd+.` di macOS) untuk membuka menu Code Actions `Better Align`.

## Shortcut Keyboard (`keymap.json`)

Buka **`zed: open keymap`** lalu tambahkan contoh binding berikut untuk meratakan seleksi dengan `Alt+A`:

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

> **Catatan:** Jika LSP utama suatu bahasa juga menyediakan `rangeFormatting` (misalnya `vtsls`, `rust-analyzer`), menggunakan **Code Actions** (`editor::ToggleCodeActions`) memastikan aksi `Better Align` selalu tersedia tanpa bentrok dengan formatter utama.

## Konfigurasi (`settings.json`)

Atur opsi Better Align melalui blok `lsp` di `settings.json` Zed:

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

Penjelasan opsi:
- **`surroundSpace`**: `[spasiKiri, spasiKanan]` di sekitar operator. Nilai negatif seperti `"colon": [-1, 1]` menempelkan `:` ke teks kiri dan meratakan nilai di sisi kanan.
- **`operatorPadding`**: `"right"` atau `"left"` saat meratakan operator dengan panjang berbeda (mis. `=` vs `+=`).
- **`indentBase`**: `"firstline"`, `"activeline"`, atau `"dontchange"`.
- **`alignFirstWord`**: `true` untuk ikut meratakan kata kedua pada deklarasi bertipe (mis. `int a = 1` vs `string longName = "x"`).
- **`alignComments`**: `true` untuk ikut meratakan trailing comment setelah operator diratakan.

## Menjalankan Tes

```bash
python3 tests/test_better_align.py
```
