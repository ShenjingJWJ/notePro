# HandwritingOCR2Doc

HandwritingOCR2Doc 是一个本地运行的命令行 OCR 工具，用于将手写笔记图片或扫描版 PDF 识别为文本，并自动导出为 TXT、Word 和 PDF 文档。

整个流程不依赖 Web 页面、数据库、用户系统或在线大模型服务，适合离线文档整理场景。

## 项目介绍

程序启动后会自动完成以下工作：

1. 扫描 `input/` 目录中的图片和 PDF
2. 将 PDF 转换为临时图片
3. 对图片执行离线预处理以提升 OCR 稳定性
4. 使用 PaddleOCR 进行中文 OCR 识别
5. 为每一页输出单独的文本文件
6. 合并所有页面文本为一个总文本文件
7. 导出 Word 文档和 PDF 文档

## 安装步骤

### 1. 准备 Python 环境

推荐使用 Python 3.11 或更高版本。

```bash
python --version
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

`requirements.txt` 已包含 `paddlepaddle`，一般可以直接完成 PaddleOCR 所需的基础运行库安装。

## 运行步骤

将需要识别的图片或 PDF 放入 `input/` 目录，然后执行：

```bash
python src/main.py
```

程序运行结束后，会在 `output/` 和 `logs/` 目录中生成结果文件。

## 目录结构

```text
project/
├── input/
├── output/
├── logs/
├── src/
│   ├── config.py
│   ├── file_scanner.py
│   ├── pdf_converter.py
│   ├── ocr_processor.py
│   ├── word_exporter.py
│   ├── pdf_exporter.py
│   ├── logger.py
│   └── main.py
├── requirements.txt
└── README.md
```

## 依赖说明

- `paddleocr`：OCR 识别引擎
- `python-docx`：导出 Word 文档
- `reportlab`：导出 PDF 文档
- `Pillow`：图像读写支持
- `pdf2image`：PDF 转图片

## PDF 支持说明

项目通过 `pdf2image` 将 PDF 页面转换为图片后再进行 OCR。

在 Windows 上，`pdf2image` 通常依赖 Poppler。请确保：

1. 已安装 Poppler
2. `pdftoppm` 可通过系统环境变量 `PATH` 访问

如果 Poppler 未正确安装，程序会记录 PDF 转换失败日志，但不会中断后续文件处理。

## OCR 优化说明

当前项目已包含第一阶段文本后处理和第二阶段图像预处理：

- 文本后处理：英文拼写纠错、词性与空格清洗、优化版导出
- 图像预处理：灰度化、自动对比度增强、锐化、轻度去噪、二值化

相关开关和参数可在 `src/config.py` 中调整。

项目还支持从本地词库文件加载现成词表：

- `assets/exam_words.txt`：领域词库，优先级更高
- `assets/english_words.txt`：通用英文词库
- `assets/ocr_corrections.json`：强制纠错映射

词库文件采用 UTF-8 编码，每行一个单词，支持用 `#` 开头写注释。你可以直接用现成市场词库或自有词库覆盖这些文件，无需改代码。

当前后处理会按以下顺序使用词库：

1. `ocr_corrections.json`：强制纠错
2. `exam_words.txt`：领域词库优先匹配
3. `english_words.txt`：通用词库兜底
4. `pyspellchecker`：最终保守纠错

## AI 二次优化

如果你希望在 OCR 之后再用在线大模型整体纠错和润色，可以在 `src/config.py` 中开启：

- `ENABLE_AI_REFINEMENT = True`
- `AI_API_BASE_URL`
- `AI_API_KEY`
- `AI_MODEL`

当前实现使用 OpenAI 兼容的 `chat/completions` 接口，因此也适用于很多兼容服务。

当前默认已按 DeepSeek 兼容接口配置：

- `AI_API_BASE_URL = "https://api.deepseek.com"`
- `AI_MODEL = "deepseek-v4-flash"`

`AI_API_KEY` 默认从环境变量 `AI_API_KEY` 读取，避免把密钥写进源码。

默认工作流会变成：

1. PaddleOCR 提取原文
2. 本地规则做第一轮清洗
3. 在线大模型做第二轮整体修正
4. 导出最终文档

## 中文字体说明

PDF 导出使用系统中文字体或项目内字体，避免中文乱码。

程序会优先尝试以下字体：

- 项目根目录 `fonts/` 下的字体文件
- Windows 系统字体，如 `Microsoft YaHei`、`SimSun`、`SimHei`

如果系统字体不可用，程序会继续回退到 ReportLab 的内置中文 CID 字体，尽量避免 PDF 中文乱码。

## 离线运行说明

项目本身按本地方式运行，不调用任何在线大模型或外部 AI 服务。

需要注意的是，PaddleOCR 在某些安装方式下首次运行可能会尝试下载模型文件。为了确保完全离线，请提前准备本地模型文件，并在 `src/config.py` 中配置：

- `TEXT_DETECTION_MODEL_DIR`
- `TEXT_RECOGNITION_MODEL_DIR`
- `TEXTLINE_ORIENTATION_MODEL_DIR`
- `PADDLEX_CACHE_DIR`

如果本地环境中模型已缓存，也可以直接运行。

当前项目已按 PaddleOCR `3.6.0` 的本地模型目录方式接入，默认使用：

- `PP-OCRv5_mobile_det_infer`
- `PP-OCRv5_mobile_rec_infer`
- `PP-LCNet_x1_0_textline_ori_infer`

默认模型目录位于项目内：

- `models/text_detection`
- `models/text_recognition`
- `models/textline_orientation`

## 输出说明

默认精简输出为：

- `output/all_text.txt`：最终整理后的合并文本
- `output/output.docx`：最终 Word 文档
- `output/output.pdf`：最终 PDF 文档
- `logs/run.log`：执行日志

如果你后面需要保留更多中间结果，可在 `src/config.py` 中打开这些开关：

- `SAVE_PAGE_TEXT_FILES`
- `SAVE_RAW_TEXT_OUTPUT`
- `EXPORT_RAW_DOCX`
- `EXPORT_RAW_PDF`

## 常见问题

### 1. 为什么 PDF 无法转换？

通常是 Poppler 未安装，或未加入系统 `PATH`。

### 2. 为什么 PDF 中文乱码？

通常是系统缺少可用中文字体，或项目内未提供可注册的 `.ttf` / `.ttc` 字体文件。

### 3. 为什么程序启动时 OCR 初始化失败？

可能原因包括：

- PaddleOCR 未正确安装
- 运行环境缺少依赖
- 本地没有可用 OCR 模型文件

### 4. 为什么某一页识别失败但程序没有退出？

这是设计行为。项目会记录错误并继续处理后续文件，避免单个坏文件导致整个任务中断。
