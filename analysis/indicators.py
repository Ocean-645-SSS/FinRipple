"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：金融指标与横截面统计
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：基于行情计算日收益率、累计收益率、均线、波动率与成交量变化率，并计算相关系数、收益率分布与收益/波动散点。
对应实验：实验一

口径说明（依据 docs/data_handoff.md 与 docs/data_dictionary.md）：
1. 收益率与标签统一使用前复权（adjust_type=qfq）行情，避免除权日产生假的跌幅；
2. 前复权基准会随未来公司行动变化，因此均线与价格水平不能当作严格 point-in-time 特征，
   该局限须在实验报告中说明；
3. 收益率一律使用小数（0.0123 表示 1.23%），缺失值返回 None，不使用 0 或前值填充。
"""
import math

import numpy as np
import pandas as pd

# 契约规定的指标输出字段，顺序固定，禁止临时改名。
OUTPUT_FIELDS = ('stock_code', 'trade_date', 'daily_return', 'return_5d',
                 'ma5', 'ma20', 'volatility_20d', 'volume_change')

# 数值列，用于统一转型，避免 CSV 中的字符串价格参与运算。
PRICE_FIELDS = ('open', 'high', 'low', 'close', 'volume', 'amount')


def prepare_frame(rows):
    """把 Repository 返回的记录整理成按股票、日期升序的 DataFrame。

    参数：
        rows (list[dict]): 行情记录，字段遵循公共契约，数值可为字符串或 None。
    返回值：
        pandas.DataFrame: 列已转为数值并按 stock_code、trade_date 升序排列。
    """
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame

    for field in PRICE_FIELDS:
        if field in frame.columns:
            frame[field] = pd.to_numeric(frame[field], errors='coerce')
    if 'stock_code' in frame.columns:
        frame['stock_code'] = frame['stock_code'].astype(str)
    frame['trade_date'] = frame['trade_date'].astype(str)

    sort_keys = ['stock_code', 'trade_date'] if 'stock_code' in frame.columns else ['trade_date']
    return frame.sort_values(sort_keys).reset_index(drop=True)


def _to_records(frame, fields):
    """把 DataFrame 转成可安全序列化的字典列表，把 NaN 与 inf 统一转为 None。

    参数：
        frame (pandas.DataFrame): 待转换数据。
        fields (tuple[str]): 输出字段顺序。
    返回值：
        list[dict]: 数值为 Python float 或 None，文本保持原样。
    """
    records = []
    for row in frame[list(fields)].itertuples(index=False, name=None):
        record = {}
        for field, value in zip(fields, row):
            if isinstance(value, str):
                record[field] = value
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                record[field] = None
                continue
            # 公共契约禁止 NaN/Infinity，非有限值一律视为缺失。
            record[field] = number if math.isfinite(number) else None
        records.append(record)
    return records


def compute_indicators(rows):
    """计算一只或多只股票的指标时间序列。

    参数：
        rows (list[dict]): 行情记录（建议前复权），可包含多只股票，按任意顺序传入。
    返回值：
        list[dict]: 按股票、日期升序的指标记录；窗口不足或分母为零时对应字段为 None。
    """
    frame = prepare_frame(rows)
    if frame.empty:
        return []

    groups = (frame.groupby('stock_code', sort=True)
              if 'stock_code' in frame.columns else [(None, frame)])
    parts = []
    for _, group in groups:
        part = group.copy()
        # 收盘价为 0 视为无效，替换为 NaN，避免出现 inf 污染响应。
        close = part['close'].replace(0, np.nan) if 'close' in part.columns else pd.Series(dtype=float)

        daily = close / close.shift(1) - 1
        part['daily_return'] = daily
        part['return_5d'] = close / close.shift(5) - 1
        part['ma5'] = close.rolling(window=5, min_periods=5).mean()
        part['ma20'] = close.rolling(window=20, min_periods=20).mean()
        # 样本标准差（ddof=1），窗口不足 20 个收益率为 None。
        part['volatility_20d'] = daily.rolling(window=20, min_periods=20).std(ddof=1)
        if 'volume' in part.columns:
            volume = part['volume'].replace(0, np.nan)
            part['volume_change'] = volume / volume.shift(1) - 1
        else:
            part['volume_change'] = np.nan
        parts.append(part)

    result = pd.concat(parts, ignore_index=True)
    fields = tuple(field for field in OUTPUT_FIELDS if field in result.columns)
    return _to_records(result, fields)


def correlation_matrix(rows, min_periods=2):
    """计算多只股票日收益率的相关系数矩阵。

    参数：
        rows (list[dict]): 行情记录，至少包含 stock_code、trade_date、close。
        min_periods (int): 计算相关系数所需的最小重叠样本数，不足则不输出该组合。
    返回值：
        dict: {'labels': [代码...], 'matrix': [[系数...]...]}，样本不足时返回空结构。
    """
    frame = prepare_frame(rows)
    if frame.empty or 'stock_code' not in frame.columns:
        return {'labels': [], 'matrix': []}

    pivot = frame.pivot_table(index='trade_date', columns='stock_code',
                              values='close', aggfunc='last')
    returns = pivot / pivot.shift(1) - 1
    correlation = returns.corr(min_periods=min_periods)
    if correlation.empty:
        return {'labels': [], 'matrix': []}

    labels = [str(code) for code in correlation.columns]
    matrix = []
    for code in correlation.columns:
        # 相关系数保留 4 位小数，缺失（样本不足）输出 None 而不是 NaN。
        matrix.append([None if pd.isna(correlation.loc[code, other])
                       else round(float(correlation.loc[code, other]), 4)
                       for other in correlation.columns])
    return {'labels': labels, 'matrix': matrix}


def return_distribution(rows):
    """按股票统计日收益率分布，用于箱线图。

    参数：
        rows (list[dict]): 行情记录。
    返回值：
        list[dict]: [{'stock_code': 代码, 'values': [日收益率...]}]，无有效数据时为空列表。
    """
    frame = prepare_frame(rows)
    if frame.empty or 'stock_code' not in frame.columns:
        return []

    result = []
    for code, group in frame.groupby('stock_code', sort=True):
        close = group['close'].replace(0, np.nan)
        values = (close / close.shift(1) - 1).dropna()
        result.append({'stock_code': str(code),
                       'values': [round(float(value), 6) for value in values]})
    return result


def scatter_points(rows):
    """计算各股票的平均日收益率与收益率标准差，用于散点图。

    参数：
        rows (list[dict]): 行情记录。
    返回值：
        list[dict]: [{'stock_code': 代码, 'return': 平均日收益, 'volatility': 标准差}]。
    """
    frame = prepare_frame(rows)
    if frame.empty or 'stock_code' not in frame.columns:
        return []

    result = []
    for code, group in frame.groupby('stock_code', sort=True):
        close = group['close'].replace(0, np.nan)
        returns = (close / close.shift(1) - 1).dropna()
        if len(returns) < 2:
            # 样本不足不输出虚假统计量。
            continue
        result.append({
            'stock_code': str(code),
            'return': round(float(returns.mean()), 6),
            'volatility': round(float(returns.std(ddof=1)), 6),
        })
    return result
