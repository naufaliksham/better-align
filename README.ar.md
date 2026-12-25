<p align="left">
  <strong>تغيير اللغة:</strong>
  <a href="README.md"><kbd>🇬🇧 en</kbd></a>
  <a href="README.id.md"><kbd>🇮🇩 id</kbd></a>
  <a href="README.zh.md"><kbd>🇨🇳 zh</kbd></a>
  <a href="README.ja.md"><kbd>🇯🇵 ja</kbd></a>
  <a href="README.ar.md"><kbd>🇸🇦 ar</kbd></a>
</p>

# Better Align لـ Zed (العربية)

إضافة لمحاذاة الأكواد البرمجية، المعاملات، الفواصل، والتعليقات الختامية عمودياً لمحرر **Zed Editor**.

## آلية العمل في Zed

تعمل هذه الإضافة كخادم لغة محلي خفيف (`better-align-lsp`) مدمج مع أكثر من 50 لغة برمجة في Zed عبر:

1. **إجراءات الكود (`textDocument/codeAction`)**:
   - **Better Align: Align** — يكتشف الكتلة البرمجية حول المؤشر (أو التحديد الحالي) تلقائياً ويحاذي المعاملات (`=`, `+=`, `:=`, `:`, `=>`, `->`, `<-`, `from`, `,`) مع التعليقات الختامية.
   - **Better Align: Align Comments Only** — يحاذي التعليقات السطرية الختامية (`//`, `#`, `--`, `;`, `%`, `/* ... */`) فقط دون تعديل الكود.
   - **Better Align: Align by '...'** — يحاذي بناءً على فاصل محدد يتم اكتشافه قرب المؤشر (بما في ذلك أعمدة `,` وجداول Markdown `|`).
2. **تنسيق النطاق (`textDocument/rangeFormatting`)**:
   - يدعم إجراء Zed المدمج **`editor: format selections`** لإمكانية ربطه باختصار لوحة مفاتيح مثل `alt-a` في `keymap.json`.
   - تنسيق المستند بالكامل معطّل افتراضياً (`enableDocumentFormatting: false`) حتى لا يتعارض مع `format_on_save`.

## المميزات الرئيسية

- **اكتشاف ذكي للكتلة البرمجية**: ضع المؤشر في أي سطر داخل الكتلة دون الحاجة إلى تحديد الأسطر يدوياً.
- **دعم متعدد اللغات**: يعمل مع TypeScript، JavaScript، Python، Rust، Go، PHP، C/C++، Java، JSON، YAML، TOML، SQL، Lua، Markdown، وغيرها الكثير.
- **الوعي بالنصوص ودورات الحياة (Lifetimes)**: يتجاهل المعاملات وعلامات التعليق داخل السلاسل النصية (`"..."`, `'...'`, `` `...` ``) ودورات حياة Rust (`'a`, `'static`)، ويميز بين `:` و `::`/`:=` وبين `=` و `==`/`===`/`!=`/`<=`/`>=`.
- **دعم عرض أحرف CJK والعرض الكامل**: يحسب عرض الأعمدة بدقة للأحرف ثنائية العرض وعلامات الجدولة (Tabs).
- **يعمل دون إنترنت 100%**: بدون أي طلبات شبكية أو تتبع.

## المتطلبات

1. **بيئة Rust (`rustup`)** مع هدف `wasm32-wasip2` (يستخدمه Zed لبناء إضافة التطوير):
   ```bash
   rustup target add wasm32-wasip2
   ```
2. توفر **Python 3** (`python3`) في مسار النظام `PATH`.

## التثبيت في Zed

### من متجر الإضافات (بعد النشر)
1. افتح Zed ثم افتح صفحة الإضافات (`Ctrl+Shift+P` / `Cmd+Shift+P` -> **`zed: extensions`**).
2. ابحث عن **Better Align** واضغط **Install**.

### كإضافة تطوير (محلياً)
1. استنسخ هذا المستودع:
   ```bash
   git clone https://github.com/naufaliksham/better-align.git
   ```
2. افتح محرر Zed، افتح لوحة الأوامر (`Ctrl+Shift+P` / `Cmd+Shift+P`) وشغّل **`zed: install dev extension`**.
3. اختر مجلد `better-align` الذي تم استنساخه.
4. افتح ملف كود واضغط **`Alt+Enter`** / **`Ctrl+.`** (أو `Cmd+.` على macOS) لإظهار قائمة إجراءات `Better Align`.

## اختصارات لوحة المفاتيح (`keymap.json`)

افتح **`zed: open keymap`** وأضف الإعداد التالي لمحاذاة التحديد باستخدام `Alt+A`:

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

> **ملاحظة:** إذا كان خادم اللغة الأساسي للغة يدعم أيضاً `rangeFormatting` (مثل `vtsls` أو `rust-analyzer`)، فإن استخدام **Code Actions** (`editor::ToggleCodeActions`) يضمن توفر أوامر `Better Align` دائماً دون تعارض مع المنسّق الأساسي.

## الإعدادات (`settings.json`)

خصّص خيارات Better Align ضمن كتلة `lsp` في ملف `settings.json` الخاص بـ Zed:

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

شرح الخيارات:
- **`surroundSpace`**: `[المسافات_يسار, المسافات_يمين]` حول المعاملات. القيم السالبة مثل `"colon": [-1, 1]` تُلصق `:` بالنص الأيسر وتحاذي القيم على اليمين.
- **`operatorPadding`**: `"right"` أو `"left"` عند محاذاة معاملات بأطوال مختلفة (مثل `=` و `+=`).
- **`indentBase`**: قاعدة المسافة البادئة (`"firstline"` أو `"activeline"` أو `"dontchange"`).
- **`alignFirstWord`**: القيمة `true` تحاذي الكلمة الثانية أيضاً في التصريحات ذات الأنواع (مثل `int a = 1` و `string longName = "x"`).
- **`alignComments`**: القيمة `true` لمحاذاة التعليقات الختامية بعد محاذاة المعاملات.

## تشغيل الاختبارات

```bash
python3 tests/test_better_align.py
```
