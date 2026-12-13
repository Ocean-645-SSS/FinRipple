# 成员 A 实验报告素材：系统架构、产业链知识图谱与风险传导引擎

- **负责人**：TODO（成员 A 姓名）
- **学号**：TODO（成员 A 学号）
- **负责模块**：`app.py`、`config.py`、`risk/`、`data/sample/graph_nodes.json`、`data/sample/relations.json`、`data/sample/events.json`、`tests/test_risk.py`、`docs/contracts/`
- **适用实验**：实验一（V1.0）与实验二（V2.0）

---

## 1. 系统总体架构

系统采用 Flask 应用工厂模式（`create_app()`）统一装配配置、数据访问层（`FileRepository` / `MySQLRepository`）及各成员业务 Blueprint，模块间通过统一 `Repository` 接口与 RESTful JSON 契约解耦。

```mermaid
flowchart TD
    UI[前端页面与 ECharts 可视化 / 成员 D] --> APP[Flask 应用工厂 app.py / 成员 A]
    APP --> BP_B[data_service Blueprint / 成员 B]
    APP --> BP_A[risk Blueprint / 成员 A]
    APP --> BP_C[analysis Blueprint / 成员 C 预留集成]
    APP --> BP_D[web Blueprint / 成员 D 预留集成]
    BP_B --> REPO[(统一数据访问层 File / MySQL)]
    REPO --> GRAPH[graph_builder.py / NetworkX DAG]
    GRAPH --> ENGINE[risk_engine.py / 拓扑传导模拟]
    REPO --> EVENT[event_analyzer.py / LLM+规则事件抽取]
    EVENT --> BP_C
```

- **V1.0（文件模式，默认）**：`DATA_MODE=file`，通过 `FileRepository('data/sample')` 读取真实快照文件，启动命令 `python app.py`。
- **V2.0（MySQL 模式）**：`DATA_MODE=mysql`，无缝切换至 `MySQLRepository()`，兼容成员 B 的 `scripts/import_data.py` 导入 `graph_nodes`、`relations`、`events` 三张 JSON 负载表。
- **零侵入集成**：`app.py` 自动探测并注册 `analysis.routes.bp`（成员 C）与 `web.routes.bp`（成员 D），在 C/D 尚未合并前可独立启动并运行全部 A/B 接口。

---

## 2. 新能源汽车产业链知识图谱设计

图谱包含 **14 个节点**（4 个产业环节节点 + 10 家经成员 B 核验的 A 股上市企业节点）与 **22 条有向边**（3 组独立情景传导边共 12 条 + 10 条企业归属边 `belongs_to`）。

### 2.1 产业环节与企业归属（10 家 A 股上市企业）

| 环节 ID | 环节名称 | 归属上市企业（代码） | 数据来源 |
|---|---|---|---|
| `stage:lithium` | 锂矿/锂盐 | 赣锋锂业（`002460.SZ`）、天齐锂业（`002466.SZ`） | 巨潮资讯公开资料（见 `companies.csv`） |
| `stage:battery_material` | 电池材料 | 容百科技（`688005.SH`）、当升科技（`300073.SZ`） | 巨潮资讯公开资料（见 `companies.csv`） |
| `stage:battery` | 动力电池 | 宁德时代（`300750.SZ`）、亿纬锂能（`300014.SZ`） | 巨潮资讯公开资料（见 `companies.csv`） |
| `stage:vehicle` | 整车制造 | 比亚迪（`002594.SZ`）、长安汽车（`000625.SZ`）、上汽集团（`600104.SH`）、广汽集团（`601238.SH`） | 巨潮资讯公开资料（见 `companies.csv`） |

> **关系边界说明**：企业与环节之间的 `belongs_to` 边仅用于行业归属映射与前端展示，**不参与传导边计算，亦不凭空推导企业间直接供应合同**。

### 2.2 情景传导边与假设权重

所有传导边均标注 `"weight_type": "assumed"` 与 `"effective_from": null`，明确作为情景假设参数（非真实经济传导弹性），不直接用于历史回测特征。

- **成本上升情景（`cost_increase` / `cost_dependency`，正向 DAG）**：
  - `stage:lithium -> stage:battery_material`（权重 `0.60`，方向 `+1`）
  - `stage:battery_material -> stage:battery`（权重 `0.40`，方向 `+1`）
  - `stage:lithium -> stage:battery`（权重 `0.20`，方向 `+1`；`stage:battery` 入边权重和 `0.60 <= 1.0`）
  - `stage:battery -> stage:vehicle`（权重 `0.45`，方向 `+1`）
- **供应收缩情景（`supply_shortage` / `supply_dependency`，正向 DAG）**：
  - `stage:lithium -> stage:battery_material`（`0.55`）、`stage:battery_material -> stage:battery`（`0.50`）、`stage:lithium -> stage:battery`（`0.15`）、`stage:battery -> stage:vehicle`（`0.60`）
- **下游需求下降情景（`demand_drop` / `demand_dependency`，独立逆向 DAG）**：
  - `stage:vehicle -> stage:battery`（`0.65`）、`stage:battery -> stage:battery_material`（`0.55`）、`stage:battery_material -> stage:lithium`（`0.50`）、`stage:battery -> stage:lithium`（`0.20`；`stage:lithium` 入边权重和 `0.70 <= 1.0`）

---

## 3. 风险传导算法与案例计算

### 3.1 数学公式

在指定情景的无环有向子图 $G_s = (V_s, E_s)$ 上，仅截取从冲击源 $s \in V_s$ 可达的子图并按拓扑序计算：

$$R[s] = \text{shock\_pct}$$

$$R[v] = \sum_{u \in \text{Pred}(v)} R[u] \cdot w_{u,v} \cdot d_{u,v}, \quad \forall v \in \text{Reachable}(s) \setminus \{s\}$$

其中 $w_{u,v} \in [0, 1]$ 且满足 $\sum_{u \in \text{Pred}(v)} w_{u,v} \le 1$，$d_{u,v} \in \{-1, +1\}$。不可达节点敞口为 $0$。

### 3.2 案例手算核对（`cost_increase`，`source_node="stage:lithium"`，`shock_pct=20`）

1. `stage:lithium`：$R = 20.0$
2. `stage:battery_material`：$R = 20.0 \times 0.60 = 12.0$
3. `stage:battery`（多父节点求和）：$R = 12.0 \times 0.40 + 20.0 \times 0.20 = 4.8 + 4.0 = 8.8$
4. `stage:vehicle`：$R = 8.8 \times 0.45 = 3.96$

---

## 4. 权重敏感性分析（真实运行结果）

数据文件：[`results/risk/sensitivity_analysis.json`](../../../results/risk/sensitivity_analysis.json)。对比低（`0.7x`）、中（`1.0x` 基准）、高（`1.2x`，自动截断确保入边和 $\le 1$）三档假设权重下的各环节情景敞口指数：

| 情景（源节点 / 冲击） | 权重档位 | `stage:lithium` | `stage:battery_material` | `stage:battery` | `stage:vehicle` |
|---|---|---|---|---|---|
| `cost_increase`（锂矿 / `+20`） | 低（0.7x） | 20.0000 | 8.4000 | 5.1520 | 1.6229 |
| `cost_increase`（锂矿 / `+20`） | 中（1.0x） | 20.0000 | 12.0000 | 8.8000 | 3.9600 |
| `cost_increase`（锂矿 / `+20`） | 高（1.2x） | 20.0000 | 14.4000 | 11.7120 | 6.3245 |
| `supply_shortage`（锂矿 / `+20`） | 低（0.7x） | 20.0000 | 7.7000 | 4.7950 | 2.0139 |
| `supply_shortage`（锂矿 / `+20`） | 中（1.0x） | 20.0000 | 11.0000 | 8.5000 | 5.1000 |
| `supply_shortage`（锂矿 / `+20`） | 高（1.2x） | 20.0000 | 13.2000 | 11.5200 | 8.2944 |
| `demand_drop`（整车 / `-20`） | 低（0.7x） | -2.5002 | -3.5035 | -9.1000 | -20.0000 |
| `demand_drop`（整车 / `-20`） | 中（1.0x） | -6.1750 | -7.1500 | -13.0000 | -20.0000 |
| `demand_drop`（整车 / `-20`） | 高（1.2x） | -9.9216 | -10.2960 | -15.6000 | -20.0000 |

**结论**：由于多层传导呈乘积衰减特征，终端环节对传导权重的敏感度呈非线性放大（例如 `cost_increase` 下，权重从低档升至高档时，`stage:vehicle` 敞口由 `1.6229` 升至 `6.3245`，增幅约 2.9 倍）。

---

## 5. 2023–2025 真实新闻事件抽取结果与成员 C 协作说明

对成员 B 提供的 2023–2025 年 **58 篇**真实财经新闻运行 `risk/event_analyzer.py`（离线规则模式 `rule_v1.0`），生成 `data/sample/events.json`：

- **核验状态**：`verified` 52 条、`pending_review` 6 条（未命中明确风险关键词的 `other` 类新闻自动标为待审核）。
- **事件类型分布**：`policy_change`（21）、`market_competition`（14）、`cost_decrease`（9）、`other`（6）、`supply_expansion`（3）、`cost_increase`（2）、`demand_increase`（2）、`demand_drop`（1）。
- **环节分布**：`stage:vehicle`（34）、`stage:battery`（16）、`stage:lithium`（8）。
- **数值幅度覆盖**：仅 **3 篇**在证据句中明确报道了可直接核验的变动百分比，其余 55 篇严格按契约将 `shock_magnitude` 置为 `null`（绝不虚构）。
- **给成员 C 的特征接口**：`GET /api/events/features?start_date=2023-01-01&end_date=2025-12-31` 默认仅汇总 `verified` 且具备真实 `published_at` 的 52 条事件（覆盖 48 个独立日期）。鉴于数值型 `shock_magnitude` 仅 3 条、事件覆盖稀疏，若增强特征样本量不足，建议成员 C 在实验二中如实报告稀疏性限制并以基线对照为主。

---

## 6. 测试与验证结果

运行命令：`.venv/bin/python -m pytest -v`（同时覆盖成员 A 的 `tests/test_risk.py` 与成员 B 的 `tests/test_data.py`）：

- **总计**：21 项测试全部通过（`21 passed in 0.65s`）。
- 覆盖范围：图谱校验（环路、越界权重、入边和超限、未知节点）、传导公式与多父节点/负向边测试、默认权重不可变性、敏感性分析、规则模式与大模型防幻觉校验（模拟编造引文和数值自动降级 `pending_review`）、Flask 应用工厂与全部 A/B 接口 HTTP 状态码契约。

---

## 7. 局限性与改进方向

1. 当前传导权重为人工假设参数，尚未利用企业历史成本占比或投入产出表进行实证标定，输出仅为“假设情景敞口指数”。
2. 静态线性 DAG 未刻画库存缓冲、长协锁价与滞后传导周期。
3. 历史新闻样本量（58 篇）相对 3 年交易日仍较稀疏，离线规则模式对隐含因果关系的语义泛化能力有限；配置真实 `LLM_BASE_URL` 与 `LLM_API_KEY` 后可启用在线大模型增强抽取，并继续受防幻觉核验机制约束。
