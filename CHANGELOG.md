# Changelog

## 2026-06-15

### Added
- `run_one_by_one.py`: 逐一处理脚本，PDF → Markdown → 清理文本，结果追加到 `output/final.txt`
  - 断点续传：已处理的 PDF 名记录在 `output/done.txt`，重跑自动跳过
  - 全程内存清理，无临时目录，节省磁盘 I/O
  - 清理逻辑与原 `txt_clean.py` 完全等价（LaTeX 去除、fullwidth→halfwidth、去图片行、空格规范化、去参考文献、短行/英文比/长行切分过滤）

### 与旧版 GM_code/1.Data_collect/4_txt_clean 的对比

| 项目 | 旧版 (GM_code) | run_one_by_one.py |
|------|---------------|-------------------|
| LaTeX 规则数 | 11 条 | 24 条（新增 `\mathbf` `\mathit` `\mp` `\times` `\cdot` `\left[` `\right]` `\leftarrow` `\approx` `\geq` `\leq` `\neq` `\sqrt`） |
| 图片行匹配 | `^!.*`（所有 `!` 开头的行） | `^!\[.*?\]\(.*?\)`（仅 Markdown 图片语法，避免误删正文） |
| HTML 标签处理 | 无 | 去除 `<sup>` `<sub>`，保留内容 |
| `[数字]` 引用行 | 不过滤 | 过滤（`^\[?\d+[\].]` 开头的行删除） |
| `参考文献` 残留行 | 不过滤 | 过滤（stage3 截断后仍可能残留，再次删除） |
| 短行阈值 | readme 写 10，代码实为 20 | 20（与代码一致） |
| 英文比阈值 | 0.2 | 0.2（相同） |
| 处理方式 | 多脚本 + 多临时目录，批量处理后合并 | 单脚本，逐文件内存处理，直接追加到 final.txt |
| 断点续传 | 无 | 有（done.txt 记录已处理文件名） |
