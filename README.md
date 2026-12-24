<p align="center"><img src="assets/taionis-logo.png" width="100" alt="Taionis 太元"></p>
<h1 align="center">Taionis PDF-Word · PDF 转可编辑 Word</h1>
<p align="center"><b>从 PDF 还原段落、表格和插图，生成可编辑的 Word 文稿</b></p>
<p align="center"><a href="README.md">中文</a> · <a href="README.en.md">English</a></p>

![Taionis PDF-Word sample](docs/review.png)

按页提取文字和带框线表格，保留独立插图区域。文字按行写入原生段落，复杂分栏、合并单元格和公式需另行核对。

扫描识别可选 Mac 的 Vision 与 Swift 工具链，或安装 Tesseract 并加入 PATH。中文需安装对应语言包，使用 `--ocr tesseract --lang chi_sim+eng`。

## 安装与调用

下载 [ZIP 压缩包](https://github.com/RongpengGong/Taionis-PDF-Word/archive/refs/heads/main.zip) 并解压，在项目目录打开终端。需要 Python 3.9 或以上版本。Mac 运行 `python3 install.py`，Windows 运行 `py -3 install.py`。默认安装到 Codex，也可以在命令末尾添加 `claude` 或 `dsh`。已有安装目录不会被覆盖。安装后新开一个对话，附上输入材料。

> 将这份 PDF 转成可编辑 Word，核对内容和分页。

## 试跑示例

以下为模拟示例，在源码目录运行。Windows 可将 python3 换成 py -3。重复运行时更换输出目录。安装 LibreOffice 后可以并排预览最多 12 页。复核和进度回放在独立的本地浏览器页面展示，报告可能包含原文。已在 Mac 测试，Windows 启动路径已做模拟测试，待真机验证。

```bash
python3 -m pip install -r requirements.txt
python3 run.py doctor
python3 run.py build --input examples/source.pdf --out demo --preview
python3 run.py check --input examples/source.pdf --out demo
python3 tests/test_workflow.py
```

[SKILL.md](SKILL.md) · [Format](references/format.md) · [Examples](examples/) · [Taionis](https://github.com/RongpengGong)
