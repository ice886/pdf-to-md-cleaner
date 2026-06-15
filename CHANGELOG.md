# Changelog

## 2026-06-15 — 清洗逻辑增强 + 自动清理中间文件

### 与旧版 4_txt_clean 的差异

| 项目 | 旧版 (4_txt_clean) | 新版 (pdf_md_pipeline) |
|------|-------------------|----------------------|
| LaTeX规则 | 10条替换 | 21条（新增 \mathbf, \mathit, \mp, \times, \cdot, \left[, \right], \leftarrow, \approx, \geq, \leq, \neq, \sqrt{}） |
| HTML标签 | 无处理 | 删除 `<sup>`, `<sub>` 标签，保留内容 |
| 图片行匹配 | `^!.*\s*$`（匹配所有!开头行） | `^!\[.*?\]\(.*?\)\s*$`（精确匹配md图片语法） |
| 参考文献过滤 | 仅删除"参考文献"行及之后内容 | 额外删除 `[数字]` 开头的引用行 + 含"参考文献"的行 |
| 短行阈值 | 代码20/readme说10，不一致 | 统一为20，config可配 |
| 英文比例阈值 | 代码0.2/注释说0.5，不一致 | 统一为0.2，config可配 |
| 文件合并顺序 | `os.listdir`（无序） | `sorted()`（确定性排序） |
| 中间文件 | 全部保留（all_1~5.txt, txtHaveDel_1~3/） | 自动清理，只保留 final.txt |
| 转换记录 | 无 | 保留 magic-pdf/ 目录结构用于断点续跑（仅 full 模式清理） |
| 架构 | 2个独立脚本，硬编码路径 | 模块化 + CLI子命令 + config.py 集中配置 |

### Changed
- **txt_clean.py:** Stage 1 新增 `remove_html_tags()` 清除 `<sup>`/`<sub>` 标签
- **txt_clean.py:** 行过滤增加删除"参考文献"行 + `[数字]` 开头的引用行
- **txt_clean.py:** 清洗完成后自动删除 stage1/2/3 目录和 all.txt
- **main.py:** `cmd_full` 完成后自动删除 magic-pdf/ 和 txt/ 中间目录

---

## 2026-06-15 — MinerU v2.x compatibility + import fix

### Fixed
- **pdf_to_md.py: `magic-pdf` → `mineru` CLI migration.** The installed MinerU v2.7.6
  removed the old `magic-pdf pdf-command --pdf --inside_model --model_mode` CLI.
  Replaced with the current `mineru -p <pdf> -o <out> -b <backend> -m <method>` syntax.
- **pdf_to_md.py: API mode rewrite.** `convert_one_api()` now uses
  `mineru.cli.common.do_parse` / `read_fn` instead of the removed `UNIPipe` class.
- **pdf_to_md.py: Recursive .md discovery.** `pdf_already_done()` and
  `move_md_to_txt()` now use `os.walk` to find `.md` files in the new nested
  output structure (`output/<pdf>/<method>/<pdf>.md` instead of the old flat
  `output/<pdf>/<pdf>.md`).
- **txt_clean.py: Missing import.** `run_clean()` referenced `TXT_OUTPUT_DIR` but
  it wasn't in the `from config import ...` block — `NameError` at runtime.

### Changed
- **config.py:** Removed `MINERU_MODEL_MODE` and `MINERU_INSIDE_MODEL` (no longer
  valid CLI options). Added `MINERU_BACKEND` (default `"pipeline"`) and
  `MINERU_PARSE_METHOD` (default `"auto"`) matching the v2.x click CLI flags.
