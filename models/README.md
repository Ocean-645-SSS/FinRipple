# 模型产物目录

**入库的只有本说明文件与 `.gitignore`；训练产物（`*.joblib`、`*.json`）一律不入库。**

原因有两个：

1. Git 不跟踪空目录：若不保留这两个文本文件，队友 clone 下来不会有 `models/` 目录，
   首次训练的目标路径就不存在；
2. 随机森林模型约 1.4 MB，且可由固定随机种子 `random_state=42` 完整复现；
   提交二进制既占空间，又容易与代码版本脱节。课程验收需要的「能真实训练并给出指标」
   已固化在 `docs/report/C/V2_report_material.md` 与 `docs/contracts/ml_example.json`。

`POST /api/ml/train` 在运行时把模型写到本目录，新增文件不会影响已入库的两个文本文件。

目录位置默认是**项目根目录下的 `models/`**（由 `analysis/models.py` 基于文件位置推出，与从哪个工作目录启动无关），
可用环境变量 `MODEL_DIR` 指向其它持久化目录。

## 产物结构

每次训练生成两个同名文件，`<run_id>` 形如 `classification-20261209164009-85058a`：

| 文件 | 内容 |
|---|---|
| `<run_id>.joblib` | 模型本体、缺失值填充器、特征顺序、聚类用的标准化器 |
| `<run_id>.json` | 训练/测试区间与样本量、模型参数、评估指标、预测序列、混淆矩阵、簇信息、sklearn 版本、训练耗时 |
| `latest.json` | 各模型类型最近一次训练的 `run_id` 索引，供 `/api/ml/predict` 使用 |

## 如何重建

在仓库根目录执行（路径均为相对路径，任何机器通用）：

```powershell
python -m pip install -r requirements.txt
python app.py
```

另开一个终端，用 Flask 测试客户端触发一次训练并取回 `run_id`，不需要服务在跑：

```powershell
python -c "from app import create_app; c=create_app({'DATA_DIR':'data/sample'}).test_client(); print(c.post('/api/ml/train', json={'model_type':'classification'}).json['data']['run_id'])"
```

或者直接调用运行中的服务：

```powershell
curl -X POST http://127.0.0.1:5000/api/ml/train -H "Content-Type: application/json" -d "{\"model_type\":\"classification\"}"
```

模型参数固定为 `random_state=42`，同样的数据与代码会得到同样的指标。

## 安全约束

只有 `run_id` 匹配 `^[a-z]+-\d{14}-[0-9a-f]{6}$` 且解析后仍位于本目录内时才会被加载，
避免通过构造 `run_id` 读取任意路径下的 joblib 文件。
