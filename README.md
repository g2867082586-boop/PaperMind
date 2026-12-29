# PaperMind

数学试卷版面识别、人工标注与反馈选样实验。系统用 YOLO11s 定位题目、说明和答题区，用 PP-OCRv5 识别文字行，再把用户反馈关联到产生错误时的预测快照和模型版本。

本仓库整理自课程项目修订版，提供源码、环境锁文件、实验协议和测试。**不含试卷原图、手写作答、识别文本、标注平台账户和模型权重**。无需下载试卷即可运行下面的部分测试。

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
| [demo](demo/) | 离线网页前端、ONNX 推理与导出源码 |
| [artifacts/loop/source](artifacts/loop/source/) 与 [online-source](artifacts/loop/online-source/) | 历史实验冻结的代码快照 |
| [reports](reports/) | 早期版面检测、三折训练、困难样本与迁移实验记录 |
| [vendor](vendor/) | 随原工程提供的 PaddleOCR 组件及其许可 |

## 实验结果与边界

数学子集来自 [ExamOCRBench Task 2](https://huggingface.co/datasets/jiangxuhao/ExamOCRBench)。694 页经隔离与近重复分组后保留 536 页，训练侧 336 页，验证 80 页，测试 120 页。

- **人工标注**　同一名标注者对 24 张不同试卷进行配对对照。从首次有效动框到提交，纯手工与校正预标注的单页中位耗时分别为 21.78 秒和 18.29 秒。未匹配参考框占比分别为 50.55% 和 20.58%，改善主要来自答题区。计时未包含首次动框前的阅读。
- **反馈选样**　从相同的 30 页开始，用公开参考标注模拟错误反馈。等页数时第三轮反馈组测试 mAP50 为 42.97%，随机组为 41.04%，前者多 524 个训练框。控制标注量后的第三轮平均差为 0.70 个百分点，95% 区间覆盖零，尚不能断言反馈选样稳定占优。
- **全量融合**　早期 1280 输入的融合实验在同一历史测试集上达到 74.85% mAP50。闭环选样对照使用 960 输入并冻结骨干，两组结果不能直接相加。

## 完整运行条件

[课程包运行记录](答辩与复现.md) 与 [补充实验说明](experiments/budget/复现实验.md) 描述原始实验环境。完整服务原先面向 macOS Apple Silicon、Python 3.11 和 uv，依赖分别见 loop 下的三个锁文件。启动脚本使用 Bash 和类 Unix 虚拟环境路径，Windows 原生运行需适配。

- 拥有原始课程材料时，请在本机单独解压完整的源码与模型包，按照原包的清单运行核验与重放，再准备授权数据。公开仓库不含原包校验清单、逐页标注、评估轨迹、训练缓存或预训练权重。
- 离线网页的图片、幻灯片、预测回放和内嵌权重应从获授权的完整版资源中本地加载。只克隆仓库无法直接运行完整演示。
- 人工标注复算脚本需要同目录的“核验数据.json”。补充实验的记录及权重需从对应的完整实验目录加载。请将本地账户、原始图片和修订数据保留在私有环境。

第三方组件说明见 [NOTICE](demo/web/NOTICE.txt)、[许可文件](demo/web/licenses/) 和 [PaddleOCR 许可](vendor/LICENSE)。数据使用与再分发请遵循各自来源的授权条件。
