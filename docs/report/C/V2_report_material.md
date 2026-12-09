# 成员 C · 实验二（V2）报告素材：机器学习

> 全部指标来自 `data/sample` 真实快照（10 家企业、7270 条前复权日线，2023-01-03～2025-12-31）的实际训练结果，
> 可由 `POST /api/ml/train` 复现（固定 `random_state=42`）。未执行项在文末单列。

## 1. 样本与标签

| 项目 | 设定 |
|---|---|
| 样本键 | `(stock_code, trade_date)`，输入只用 t 日收盘及之前的信息 |
| 基线特征（8 个） | `daily_return`、`return_5d`、`return_20d`、`volatility_5d`、`volatility_20d`、`ma5_ratio`、`ma20_ratio`、`volume_change` |
| 分类标签 | `close[t+5]/close[t]-1 <= -0.05`，1 = 未来 5 日累计跌幅达 5%（阈值为实验定义） |
| 回归目标 | `std(日收益率[t+1..t+5], ddof=1)`，即未来 5 日日波动率 |
| 尾部处理 | 每只股票最后 5 个交易日标签未知，全部剔除 |
| 增强特征 | `enhanced` 依赖成员 A 的事件抽取，当前覆盖稀疏且未联调，**未实现**，请求时明确返回 400 |

## 2. 时间划分与防泄漏（C09）

| 项目 | 设定 |
|---|---|
| 训练集 | `trade_date <= 2024-12-31` **且** `label_end_date <= 2024-12-31` |
| 测试集 | `2025-01-01 ~ 2025-12-31` |
| 训练样本 | 4790（实际日期 2023-01-03～2024-12-24） |
| 测试样本 | 2380（实际日期 2025-01-02～2025-12-24） |
| 跨界样本 | 训练集末尾 50 条（10 只 × 5 日）因标签窗口跨入测试期被**删除** |
| 缺失填充 | `SimpleImputer(median)` 只在训练集 `fit`，再变换测试集与在线预测 |
| 调参 | 回归的 alpha 只用训练集内 `TimeSeriesSplit(3)` 选择，测试集不参与 |

## 3. 分类（C06）

参数：`RandomForestClassifier(n_estimators=100, max_depth=8, random_state=42, class_weight='balanced')`

| 指标 | 模型 | 多数类基线 |
|---|---|---|
| Accuracy | 0.643277 | **0.905462** |
| Precision | 0.098972 | 0 |
| Recall | 0.342222 | 0 |
| F1 | 0.153539 | 0 |
| ROC-AUC | **0.518185** | — |
| 正类比例 | 0.094538 | — |
| 混淆矩阵 | `[[1454, 701], [148, 77]]` | — |

**诚实的结论**：模型准确率**低于**多数类基线（0.643 < 0.905），因为基线把所有样本判为“不跌”就能拿到 90.5%；
模型换来了 34.2% 的召回率和 0.154 的 F1，即能识别出约三分之一的显著下跌样本。
ROC-AUC 0.518 接近随机，说明**这 8 个行情特征对“未来 5 日跌超 5%”几乎没有预测力**，这是数据与问题的真实难度，
不用准确率粉饰。特征重要性前三：`volatility_20d` 0.2059、`return_5d` 0.1508、`ma20_ratio` 0.1316。

## 4. 回归（C07）

参数：`RidgeCV(alphas=[0.1, 1, 10, 100], cv=TimeSeriesSplit(3))`，训练集内选中 `alpha=0.1`

| 指标 | 模型 | 历史波动率基线（t 日 vol20） |
|---|---|---|
| MAE | **0.009919** | 0.011198 |
| RMSE | **0.013679** | 0.015351 |
| R² | **0.150396** | -0.069968 |
| 样本量 | 2380 | 2380 |

结论：波动率有较强持续性，Ridge 相比「直接用历史 20 日波动率」把 MAE 降低约 11.4%、把 R² 从负值提升到 0.15。
这是本模块唯一明确优于基线的模型。

## 5. 聚类（C08）

样本：公司—月特征快照（月均值），训练期 120 个快照。
参数：`StandardScaler` + `KMeans(n_init=10, random_state=42)`，初始 `k=3`，按轮廓系数在 2~5 中选择。

| k | 轮廓系数（训练） | 惯性 |
|---|---|---|
| **2** | **0.439690** | 1206.963 |
| 3 | 0.261081 | 932.312 |
| 4 | 0.248405 | 772.864 |
| 5 | 0.238940 | 684.988 |

最终 `k=2`，测试期轮廓系数 0.393903，簇规模 88 / 32（不均衡，需在报告中说明）。
簇中心（原始特征尺度）显示两簇在 `return_20d`（-0.038 vs 0.121）与 `volatility_20d`（0.021 vs 0.035）上分化最明显，
即「低收益低波动」与「高收益高波动」两类月份。**这是画像分组，不是未来收益预测**。

## 6. 接口与产物（C12）

| 接口 | 行为 |
|---|---|
| `POST /api/ml/train` | 训练并落盘，返回 `run_id`、`model_version`、`metrics`、`params`、训练/测试区间、耗时 |
| `POST /api/ml/predict` | 用该类型最近一次模型预测；`as_of_date` 超出数据范围返回 400 |
| `GET /api/ml/evaluation?run_id=` | 返回 `metrics`、`series`、`confusion_matrix`、`clusters` |

- 模型与元数据写入 `models/<run_id>.joblib` / `.json`，`models/latest.json` 记录各类型最近一次 `run_id`；
- 预测结果写入 `data/runtime/predictions.json`（运行时目录，不入库），不污染 `data/sample` 快照；
- `run_id` 需匹配固定格式且解析后仍在 `models/` 内，避免加载任意路径的 joblib；
- 训练耗时：分类 0.81 s、回归 0.24 s、聚类 0.37 s（本机，CPU，无 GPU）。

## 7. 局限（必须写进报告）

1. **分类模型弱于多数类基线**，ROC-AUC≈0.52，说明行情特征对该标签几乎无预测力；结论是“本特征集不足以预测 5 日 5% 下跌”，不是“模型没调好”；
2. `enhanced`（事件/产业链特征）未实现，因此**没有 baseline vs enhanced 的对照**，原因：成员 A 的事件抽取覆盖稀疏且数值幅度仅 3 条；
3. 输出概率**未校准**（未做 Platt/Isotonic），只能比较相对高低；
4. 财务特征因 `available_from` ≈ 披露日+1 年，训练期几乎不可得，未进入特征；
5. 前复权价格水平随未来公司行动变化，`ma5_ratio/ma20_ratio` 不是严格 point-in-time；
6. 未做超参数搜索与多折前推验证，仅使用固定初始参数与单次时间切分；
7. 聚类簇规模不均衡（88/32），k=2 的轮廓系数虽最高但解释粒度较粗；
8. 样本包含每只股票前约 19 个交易日的特征预热空值（`volatility_20d`、`ma20_ratio`、`return_20d` 为 NaN），
   10 只约 190 条、占 2.6%，这些样本未剔除，而是由训练集中位数填充，此点已在特征工程说明中记录；
9. `series` 已包含 `stock_code`，前端可按公司筛选；未做按公司分组的指标拆分，整体系数仍为混合池结果。

## 8. 截图清单（实验二至少 10 张，C 负责其中 4 张）

1. 分类混淆矩阵与指标（`/api/ml/evaluation` 返回截图）；
2. 分类预测概率与真实标签对比曲线（`series`）；
3. 回归真实/预测曲线与 MAE/RMSE/R²；
4. 聚类散点（按簇着色）与簇规模；
5. 三个训练接口的请求/响应截图（含 `run_id`、`model_version`）；
6. 预测接口截图（含“超出数据范围返回 400”的对比）；
7. `models/` 目录与 `latest.json` 截图；
8. `DATA_MODE=mysql` 下 502 提示截图（说明已显式处理）。

## 9. 本次改动文件

```
analysis/features.py        build_feature_table / build_dataset / 标签与基线特征
analysis/classification.py  新文件：随机森林
analysis/regression.py      新文件：Ridge
analysis/clustering.py      新文件：标准化 + KMeans
analysis/evaluation.py      新文件：分类/回归/聚类指标与基线
analysis/models.py          新文件：产物存取与 latest 索引
analysis/pipeline.py        新文件：训练/预测编排（防泄漏逻辑集中在此）
analysis/routes.py          新增 /api/ml/train、/api/ml/predict、/api/ml/evaluation
tests/test_analysis.py      新增 7 项机器学习测试（共 26 项）
docs/contracts/ml_example.json   真实响应样例
models/README.md            产物说明（joblib 与 json 不入库）
```

## 10. 依赖与运行环境

| 项目 | 说明 |
|---|---|
| 新增依赖 | `scikit-learn>=1.3,<2`、`joblib>=1.3,<2`，**需由成员 A 加入 `requirements.txt`**（C 不擅自修改公共依赖文件） |
| 缺失时的行为 | 三个 `/api/ml/*` 接口返回 **503** + 明确提示；`app.py` 与其余接口照常启动（ML 模块改为惰性导入，不再在导入期依赖 sklearn） |
| 实测版本 | Python 3.14.7、pandas 3.0.6、numpy 2.5.3、scikit-learn 1.9.1、joblib 1.6.0、pytest 9.2.0 |
| 兼容性验证 | 在 **pandas 2.3.3** 环境下重跑 `tests/test_analysis.py`，同样 **26 passed**，因此 `requirements.txt` 现有的 `pandas>=2.0,<3` 与实测的 3.0.6 都可用；建议 A 放宽到 `<4` 就无需二选一 |
| 模型目录 | 默认 `项目根目录/models`（由 `analysis/models.py` 的 `BASE_DIR` 推出，与启动工作目录无关），可用环境变量 `MODEL_DIR` 覆盖 |

## 11. 未执行项

- **未执行**：`enhanced` 特征对照实验（依赖成员 A，尚未满足数据条件）；
- **未执行**：前端联调（D 的模型分析页尚未接接口）；
- **未执行**：MySQL 模式下的模型取数（前复权表未入库，接口返回 502）。
