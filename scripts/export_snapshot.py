"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：样本多格式导出
负责人：待填写
学号：待填写
模块功能：将真实样本导出 JSON 与 Excel，空值不填零。
对应实验：实验一、实验二
"""
import json
from pathlib import Path
import pandas as pd
from data_service.repository import FileRepository


def main():
    """导出企业、行情与财务样本；无需参数，无返回值。"""
    root = Path('data/sample')
    repository = FileRepository(root)
    datasets = {'companies': repository.get_companies(), 'stock_prices': repository.get_stock_prices(), 'financials': repository.get_financials()}
    (root / 'stock_prices.json').write_text(json.dumps(datasets['stock_prices'], ensure_ascii=False, allow_nan=False), encoding='utf-8')
    with pd.ExcelWriter(root / 'financial_data.xlsx', engine='openpyxl') as writer:
        for name, rows in datasets.items():
            pd.DataFrame(rows).to_excel(writer, sheet_name=name, index=False)
    print({name: len(rows) for name, rows in datasets.items()})


if __name__ == '__main__':
    main()
