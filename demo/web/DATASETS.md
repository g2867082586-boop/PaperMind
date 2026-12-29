# 数据集、划分与标注

[课堂样本清单](samples/manifest.json)。下文列出的训练脚本和配置路径位于原研究工程。

## 01　项目主数据

[jiangxuhao / ExamOCRBench](https://huggingface.co/datasets/jiangxuhao/ExamOCRBench) 的 Task 2 数学子集，固定版本 `2a2dbb390b5e5313c7da7e4080de45e5c9f46774`。来源是上游公开的 train 文件。下文的训练、验证和测试是 **PaperMind 自己按近重复组锁定的划分**，与上游隐藏测试集无关。

- 取 694 页数学图片。63 页隔离，95 页近重复不作为代表，最终保留 536 页。`scripts/math_split.py` 用像素、感知哈希、题干重叠和已查阅页面约束分组，随机种子 42。没有完整的出版社、整卷 ID，无法保证所有版式来源互斥。
- 开发阶段先看前 40 页，其中训练 30、开发验证 8、隔离 2。原 30 页包含在后来的 336 页内。`configs/lines.json` 保存早期识别头所用的逐行转录。三折独立生成阶段改用固定的原始 PP-OCRv5 特征。
- 本包从原始数学子集取 21 个不同分组的实拍页，按版式和可读性选取。保留部分困难案例。原图嵌在 images 目录的脚本内，区域标注与预测保存在 index.js。21 个图像哈希与划分清单一致。网页选择器的「训练集」对应 `split=full`，「测试集」对应 `split=test`。没有用验证页补数。

| 项目划分 | 页 | 题目 | 说明 | 答题区 | 随包原图 |
|---|---:|---:|---:|---:|---:|
| 训练 | 336 | 2817 | 668 | 5080 | 10 |
| 验证 | 80 | 635 | 158 | 1143 | 0 |
| 测试 | 120 | 964 | 237 | 1822 | 11 |

试卷 402 是课堂演示用的补充案例，根据测试结果选取。它原本就在 120 页测试集中，没有改变划分、模型或分数。试卷 333 保留了融合后边界缩短的反例。

### 题型与检测类别

按所属 Section 的 `section_task_type` 汇总，536 页中 4416 个 Question 包括解答与应用 1289、计算 1149、填空 1104、选择 340、判断 135、其他 399。题型标签用于描述内容。实际评分的区域依次为 `0 question`、`1 instruction`、`2 response_slot`。配图作为第四个辅助类别，不进三类 mAP50。

- 源 JSON 在 `gt.elements`，`parent_id` 记录父节点。原框为 0 至 1000 的归一化 `[左,上,右,下]`。横坐标乘原图宽度再除 1000，纵坐标乘高度再除 1000。
- 网页使用原图左上角为原点的像素坐标。samples/manifest.json 记录样本 ID、分组和原图哈希，清单中的文件名以 web 目录为起点。导出的复核任务带有原图及整页预测，测试页的 usage 字段为 audit_only。
- 回放的 YOLO 与完整模型使用相同显示阈值，题目、说明和答题区依次为 0.30、0.425、0.60。实时浏览器推理使用独立的置信度滑块。完整测试集复算使用筛选前的分数和匹配结果，保存在 evidence.js。

## 02　补充与外部数据

| 来源 | 数量和用途 | 复现入口 |
|---|---|---|
| 同一 ExamOCRBench 数学库 | 从隔离组回收 48 页用于第 5 轮对照，仅监督有效题目和说明。不得再加回原评测集 | `hardmine/prepare.py`、`artifacts/hardmine/pool.json` |
| ExamOCRBench 跨学科子集 | 同一版本选 192 页，经去重保留语文 81、英语 91，共 172 页用于迁移训练 | `hardmine/fetch.py`、`hardmine/prepare.py` |
| [Chinese Exam Question Regions](https://huggingface.co/datasets/ccace/chinese-exam-question-regions) | 数学训练 882 页、验证 15 页、测试 14 页。训练 360 份文档、318 个考试组。第 5 轮外部评测，第 6 轮按原划分做迁移与评测 | `hardmine/cc.py`、`unify/fetch.py`、`configs/cc-*-index.json` |
| [HiLEx-DLA / HiLEx](https://github.com/HiLEx-DLA/HiLEx) | 199 页英文 COCO 测试集，按 Question_Block 和 Question_Answer_Block 分开打分，仅用于外部压力测试 | `hardmine/external.py`、`hardmine/stress.py` |

新数学卷为 jz315 / ccace 数据源，版本 `7accd6f1957c1e1128f2f4dfd0c46ae323cbac28`。训练标注 7610 个整题与 244 个续题片段，共 7854 个区域，源记录未标为人工核验。详见[标注规范](https://huggingface.co/datasets/ccace/chinese-exam-question-regions/blob/main/ANNOTATION_POLICY.md)。训练时按类别屏蔽缺标，不能把未标的答题区当作背景。原页面上的题目粒度和外部整题粒度分别评测。14 页外部整题 AP50 为 90.55%，不可与原 120 页三类 mAP50 混用。

HiLEx 版本 `3bb962636c14b2630d308a77df2b3f5b768bb434`。补充来源没有混入本包 21 张样本。第 6 轮的 882 页用于独立视觉分支和行关系网络，部署的 YOLO 来自第 3 轮。

## 使用范围

随包图像包含真实手写作答。请在课程小组本地使用，避免将试卷、OCR 文本或裁片上传到在线 AI 服务或公开仓库。给外部 AI 讲解项目时优先提供手册、代码和统计表。原图权利按来源分别处理。请查阅 [ExamOCRBench 的数据说明](https://huggingface.co/datasets/jiangxuhao/ExamOCRBench/blob/main/LICENSE_DATA.txt) 和[新增数学卷的许可说明](https://huggingface.co/datasets/ccace/chinese-exam-question-regions/blob/main/LICENSE.md)。后者的标注和说明适用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，本包仅介绍其划分和用途。没有为原图另行授予公开再发布许可。第三方组件见 [NOTICE.txt](NOTICE.txt)。
