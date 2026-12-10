# FinRipple · 金融蝴蝶效应

FinRipple 是一个面向新能源汽车产业链的金融风险传导分析项目。项目关注锂矿与锂盐、电池材料、动力电池和整车制造之间的依赖关系，探索原材料涨价、供应收缩或需求下滑时，冲击可能沿哪些环节传导，以及哪些上市公司值得关注。

项目以股票行情、企业财务、公告文献和财经新闻为数据基础。系统规划结合产业链知识图谱、风险情景模拟、金融指标分析与交互式可视化，辅助理解风险来源、传播路径和企业暴露。情景模拟使用假设参数，结果用于比较不同情景下的相对影响。

## 当前可运行内容

当前版本提供金融数据快照、数据采集与查询服务，以及统一的 Flask API、产业链图谱、风险情景模拟、事件分析和成员 D 分析工作台。工作台包含十类图表、CSV/Excel/JSON 与图表 PNG 导出，并提供 PDF、采集、查询和机器学习操作入口；PDF 解析、联网采集、MySQL 与模型训练是否可用取决于本机依赖、数据和服务配置，完整联调状态见 `docs/report/D/V1_V2_report_material.md`。

在项目根目录执行以下命令可启动数据服务。该方式默认读取 `data/sample`，无需配置 MySQL。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

启动后可访问 [企业列表接口](http://127.0.0.1:5000/api/companies)。MySQL 模式的初始化步骤和配置项见 [数据服务接口文档](docs/data_api.md)。运行 `python -m pytest -q` 可执行现有测试。

## 项目文档

- [项目开发规范](FinRipple_DEV_SPEC.md)
- [团队开发规范](AGENT.md)
- [数据字典](docs/data_dictionary.md)
