# PaperMind

数学试卷版面识别、人工标注与反馈选样实验。系统用 YOLO11s 定位题目、说明和答题区，用 PP-OCRv5 识别文字行，再把用户反馈关联到产生错误时的预测快照和模型版本。

[**下载项目 ZIP（内含演示模型）**](https://github.com/g2867082586-boop/PaperMind/archive/refs/heads/main.zip) · [**模型权重与版本说明**](https://github.com/g2867082586-boop/PaperMind/releases/tag/v1.0.0)

## 打开演示

1. 下载并**完整解压**项目，进入 `demo` 目录，双击 **`PaperMind.html`**。建议用新版 Edge 或 Chrome 打开，保留旁边的 `web` 目录。无需 Python、服务器或网络。
2. 网页自动用 **F2 版面检测器**处理第一张试卷。切换「模型预测」和「参考框」查看漏检或误检，拖动置信度滑块，点击试卷放大。选择「打开自己的图片」也能在本机检测 JPG、PNG 或 WebP。
3. 「示例文字」显示 Python 完整推理预先生成的 OCR 结果，仅适用于内置样例。要实时识别自选图片中的文字，请按下一节运行。

三张练习卷和参考框由 [生成脚本](public_tools/make_samples.py) 排版生成。网页通过 ONNX Runtime Web 在浏览器内执行 960 × 960 推理。检测框只从图像像素计算，参考框和预存文字不参与检测。默认置信度为 0.25，可导出当前视图 PNG 和筛选后的检测框 JSON，坐标以原图左上角为原点，格式为 `[左, 上, 右, 下]`。

## 运行 F2 检测与中文 OCR

Windows 64 位电脑安装 **Python 3.11** 后，在解压后的项目根目录双击 **`Run-F2.bat`**。可以把自己的图片拖到该文件上。首次启动需联网，程序下载并核验权重，在项目下建立 `.venv` 和 `.ocr` 两个环境，分别安装 PyTorch、PaddlePaddle 及其他依赖。安装会占用数 GB 磁盘空间，后续启动复用本地环境。CPU 即可运行。

也可以在项目根目录打开终端。以下命令分别运行三张样例和一张指定的图片。

~~~powershell
py -3.11 run_f2.py --open
py -3.11 run_f2.py "我的试卷.jpg" --open
~~~

完成后，在 `results/F2-时间戳/` 查看 `index.html` 和 `results.json`。报告含输入图片、版面框、文字行坐标、文字与置信度。结果只保存在本机，请妥善保管。每次运行使用新目录。

- 下载受阻时，手动下载 [F2-weights.zip](https://github.com/g2867082586-boop/PaperMind/releases/download/v1.0.0/F2-weights.zip)（约 149 MB），将压缩包放到 `run_f2.py` 旁边，保持文件名不变。运行 `py -3.11 run_f2.py --weights-only` 可单独解压并核验 [SHA-256 清单](public_tools/weights.json)。检测到现有文件不匹配时程序会停止，请先备份。
- 已有两套环境时，使用 `--python` 和 `--ocr-python` 指定相应解释器路径。依赖清单见 [检测环境](public_tools/runtime.txt) 和 [文字识别环境](public_tools/ocr.txt)。其他系统可用 `python3.11 run_f2.py --open` 尝试，需要平台有对应依赖包。公开版在 Windows 上验证。
- [Research-weights.zip](https://github.com/g2867082586-boop/PaperMind/releases/download/v1.0.0/Research-weights.zip)（约 272 MB）是可选的对照实验包。含初始版 D0、R1 至 R3、F1、F3、A1、L1 检测和识别头，以及 F2 浮点和 INT8 检测器、早期 1280 浏览器模型。路径见 [研究权重清单](public_tools/research.json)。需要研究历史版本时，可按清单将文件解压到项目根目录。F2 的识别头与共用 OCR 基础模型在上面的 F2 包中。
- 发布前已移除 PyTorch 检查点里记录的个人目录路径，保留网络参数。原始试卷、学生手写作答、标注账号和历史反馈均未公开。三张样例用来演示功能，不能代替独立测试集评估。

## 从一次漏检看数据闭环

1. 识别服务保存预测与版本，用户通过请求编号上报漏检、误检、合并或边界错误。
2. 相同问题合并计数。训练侧样本送入 Label Studio 复核，验证和测试页只存档。
3. 复核结果转换为检测标签与文字行样本。每次训练引用确定的修订、代码和父模型。
4. 更新检测头与文字识别头。候选模型通过验证集精度、体积和时延检查后，才能灰度发布。旧版本保留用于回滚。

## 快速检查

在仓库根目录使用支持内置测试运行器的 Node.js 检查标注计时逻辑。此步骤不依赖 Python、模型或数据库。

~~~bash
node --test loop/timing.test.cjs
~~~

如需检查 Python 文档结构和人工标注计时，建议新建虚拟环境，在环境中运行以下命令。

~~~bash
python -m pip install numpy pillow opencv-python "pydantic>=2" pyyaml requests torch fastapi pytest
python -X utf8 -m pytest -q tests/test_core.py loop/test_timing.py
~~~

## 源码导航

| 目录 | 内容 |
| --- | --- |
| [loop](loop/) | 本地识别服务、反馈去重、Label Studio 连接、人工计时、微调和版本发布 |
| [scripts/math_split.py](scripts/math_split.py) 与 [configs](configs/) | 近重复检测、数据划分元数据、文档结构定义 |
| [papermind](papermind/) | 文档结构、图像变换、检测与 OCR 接口 |
| [experiments/audit](experiments/audit/) | 两组人工标注记录的逐页匹配与耗时复算脚本 |
| [experiments/budget](experiments/budget/) | 同时控制页数、框数和文字行数的补充实验 |
| [demo](demo/) | 可直接打开的离线网页、F2 检测器与浏览器运行库 |
| [public_tools](public_tools/) | 公开样例、标注与生成脚本，Python 推理和权重校验清单 |
| [artifacts/loop/source](artifacts/loop/source/) 与 [online-source](artifacts/loop/online-source/) | 历史实验冻结的代码快照 |
| [reports](reports/) | 早期版面检测、三折训练、困难样本与迁移实验记录 |
| [vendor](vendor/) | 随原工程提供的 PaddleOCR 组件及其许可 |

## 实验结果与边界

数学子集来自 [ExamOCRBench Task 2](https://huggingface.co/datasets/jiangxuhao/ExamOCRBench)。694 页经隔离与近重复分组后保留 536 页，训练侧 336 页，验证 80 页，测试 120 页。

- **人工标注**　同一名标注者对 24 张不同试卷进行配对对照。从首次有效动框到提交，纯手工与校正预标注的单页中位耗时分别为 21.78 秒和 18.29 秒。未匹配参考框占比分别为 50.55% 和 20.58%，改善主要来自答题区。计时未包含首次动框前的阅读。
- **反馈选样**　从相同的 30 页开始，用公开参考标注模拟错误反馈。等页数时第三轮反馈组测试 mAP50 为 42.97%，随机组为 41.04%，前者多 524 个训练框。控制标注量后的第三轮平均差为 0.70 个百分点，95% 区间覆盖零，尚不能断言反馈选样稳定占优。
- **全量融合**　早期 1280 输入的融合实验在同一历史测试集上达到 74.85% mAP50。闭环选样对照使用 960 输入并冻结骨干，两组结果不能直接相加。

## 复现历史训练和人工标注实验

[课程包运行记录](答辩与复现.md) 与 [补充实验说明](experiments/budget/复现实验.md) 描述原始实验环境。完整服务原先面向 macOS Apple Silicon、Python 3.11 和 uv，依赖分别见 loop 下的三个锁文件。启动脚本使用 Bash 和类 Unix 虚拟环境路径，Windows 原生运行需适配。

- 上方两种公开入口可独立运行。还原历史训练、Label Studio 反馈和评估需要相应的授权数据、原包清单、逐页标注和实验记录。
- 原课堂入口作为源码保存在 `demo/Course.html.template`，其中的课件、原试卷和回放资料未随公开版提供。
- 人工标注复算脚本需要同目录的“核验数据.json”。补充实验的记录及权重需从对应的完整实验目录加载。请将本地账户、原始图片和修订数据保留在私有环境。

第三方组件说明见 [NOTICE](demo/web/NOTICE.txt)、[许可文件](demo/web/licenses/) 和 [PaddleOCR 许可](vendor/LICENSE)。数据使用与再分发请遵循各自来源的授权条件。
