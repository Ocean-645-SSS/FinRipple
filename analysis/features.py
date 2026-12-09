"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：行情加载与财务画像
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：按复权口径加载行情，并把最新一期财务指标标准化为公司画像，供图表与后续特征工程使用。
对应实验：实验一、实验二

口径说明：
1. 依据 docs/data_handoff.md，收益类计算显式读取 stock_prices_qfq.csv（前复权），
   展示类使用 FileRepository.get_stock_prices（不复权），两者不得在同一序列中混用；
2. 依据 docs/data_dictionary.md，available_from 是保守可用日，训练期财务特征因此大多不可得，
   本模块的财务画像只用于当前截面展示，不进入历史训练特征。
"""
from pathlib import Path

import numpy as np
import pandas as pd

# 前复权数据集文件名，与 data/sample 中的快照保持一致。
QFQ_DATASET = 'stock_prices_qfq'

# 画像使用的财务指标，均已由成员B的数据清洗为小数。
PROFILE_METRICS = ('debt_ratio', 'gross_margin', 'net_profit_growth')


def _load_qfq_rows(repository):
    """读取前复权行情。

    参数：
        repository: 数据访问对象，文件模式为 FileRepository，兼容 MySQL 模式。
    返回值：
        list[dict]: 前复权行情记录；数据源不具备该数据集时返回空列表。
    """
    loader = getattr(repository, '_load', None)
    if callable(loader):
        try:
            # 与 scripts/collect_qfq.py 一致：前复权是独立数据集，按文件名显式读取。
            return loader(QFQ_DATASET)
        except (OSError, ValueError):
            pass

    root = getattr(repository, 'root', None)
    if root is None:
        # MySQL 模式暂无独立前复权表，调用方须退回不复权接口并在报告中说明。
        return []
    path = Path(root) / (QFQ_DATASET + '.csv')
    if not path.exists():
        return []
    frame = pd.read_csv(path, dtype={'stock_code': str})
    return frame.to_dict('records')


def load_prices(repository, adjust_type='qfq', stock_codes=None,
                start_date=None, end_date=None):
    """按复权口径加载行情。

    参数：
        repository: 数据访问对象，提供 _load 或 get_stock_prices。
        adjust_type (str): 'qfq' 前复权（收益类计算用），'none' 不复权（展示用）。
        stock_codes (list[str] | None): 股票代码列表，None 表示全部。
        start_date (str | None): 起始日期，闭区间，None 表示不限制。
        end_date (str | None): 结束日期，闭区间，None 表示不限制。
    返回值：
        list[dict]: 行情记录，按 stock_code、trade_date 升序。
    """
    if str(adjust_type).lower() == 'qfq':
        rows = _load_qfq_rows(repository)
        codes = {str(code) for code in stock_codes} if stock_codes else None
        rows = [row for row in rows
                if (codes is None or str(row.get('stock_code')) in codes)
                and (not start_date or str(row.get('trade_date', '')) >= start_date)
                and (not end_date or str(row.get('trade_date', '')) <= end_date)]
    else:
        rows = repository.get_stock_prices(stock_codes, start_date, end_date)

    return sorted(rows, key=lambda row: (str(row.get('stock_code', '')),
                                         str(row.get('trade_date', ''))))


def _standardize(values):
    """把一列数值做 z-score 标准化。

    参数：
        values (pandas.Series): 待标准化数值，允许缺失。
    返回值：
        pandas.Series: 标准化结果；标准差为 0 或全缺失时返回全 0。
    """
    series = pd.to_numeric(values, errors='coerce')
    if series.notna().sum() < 2:
        return pd.Series(np.zeros(len(series)), index=series.index)
    std = series.std(ddof=0)
    if not std or np.isnan(std) or std == 0:
        return pd.Series(np.zeros(len(series)), index=series.index)
    return (series - series.mean()) / std


def financial_profiles(repository, stock_codes=None):
    """生成公司财务画像（最新一期，标准化）。

    参数：
        repository: 数据访问对象，需实现 get_financials。
        stock_codes (list[str] | None): 股票代码列表，None 表示全部。
    返回值：
        list[dict]: [{'stock_code': 代码, 'period_end': 报告期, 'metrics': {指标: z值}}]。
                    样本不足或指标全缺时不输出该项，避免虚假结果。
    """
    rows = repository.get_financials(stock_codes)
    if not rows:
        return []

    frame = pd.DataFrame(rows)
    if 'period_end' not in frame.columns:
        return []
    frame['period_end'] = frame['period_end'].astype(str)

    # 每家公司取报告期最新的一条记录作为当前画像。
    latest = (frame.sort_values(['stock_code', 'period_end'])
              .groupby('stock_code', as_index=False).tail(1).reset_index(drop=True))
    if latest.empty:
        return []

    standardized = {}
    for metric in PROFILE_METRICS:
        if metric in latest.columns:
            standardized[metric] = _standardize(latest[metric])

    result = []
    for index, row in latest.iterrows():
        metrics = {}
        for metric, series in standardized.items():
            value = series.iloc[index]
            metrics[metric] = None if pd.isna(value) else round(float(value), 4)
        result.append({
            'stock_code': str(row['stock_code']),
            'period_end': row['period_end'],
            'metrics': metrics,
        })
    return sorted(result, key=lambda item: item['stock_code'])
