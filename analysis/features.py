"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：行情加载与财务指标
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：按复权口径加载行情，输出最新可用的财务原始指标，并生成全量企业横截面的标准化画像。
对应实验：实验一、实验二

口径说明：
1. 依据 docs/data_handoff.md，收益类计算显式读取 stock_prices_qfq.csv（前复权），
   展示类使用 FileRepository.get_stock_prices（不复权），两者不得在同一序列中混用；
2. 依据 docs/data_dictionary.md，available_from 是保守可用日，训练期财务特征因此大多不可得，
   本模块的财务画像只用于当前截面展示，不进入历史训练特征；
3. 前复权文件读取失败必须抛 RepositoryDataError，由路由层转成 502，禁止静默返回空数据。
"""
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.errors import RepositoryDataError
# 精度与取整规则统一由指标模块提供，避免两处各写一份后失配。
from analysis.indicators import OUTPUT_DIGITS, _round, prepare_frame

# 前复权数据集文件名，与 data/sample 中的快照保持一致。
QFQ_FILENAME = 'stock_prices_qfq.csv'

# 前复权文件必须具备的字段，缺失即视为数据源不可用。
QFQ_REQUIRED_COLUMNS = ('stock_code', 'trade_date', 'close', 'volume')

# 画像与财务原始指标使用的字段，均已由成员B的数据清洗为小数。
PROFILE_METRICS = ('debt_ratio', 'gross_margin', 'net_profit_growth')

# MySQL 模式缺少前复权数据源时的提示，路由层直接透传给前端。
MYSQL_QFQ_MESSAGE = ('MySQL 模式暂无前复权数据源：请先由成员 B 导入 adjust_type=qfq 的行情，'
                     '或改用文件模式（DATA_MODE=file）')


def _qfq_path(repository):
    """定位前复权文件。

    参数：
        repository: 数据访问对象；文件模式需带 root 属性。
    返回值：
        pathlib.Path: 前复权 CSV 路径。
    异常：
        RepositoryDataError: 数据源不具备前复权能力（如 MySQL 模式）。
    """
    root = getattr(repository, 'root', None)
    if root is None:
        # 临时方案：等待成员B的 Repository 支持 adjust_type 参数；提案见 docs/contracts/qfq_query_proposal.json。
        raise RepositoryDataError(MYSQL_QFQ_MESSAGE)
    return Path(root) / QFQ_FILENAME


def _load_qfq_rows(repository):
    """读取前复权行情（唯一的临时直读文件入口）。

    依据 docs/data_handoff.md「前复权应显式读取 stock_prices_qfq.csv」，
    该函数集中承担直读逻辑，后续 Repository 支持 adjust_type 参数后整体替换。

    参数：
        repository: 数据访问对象，文件模式需带 root 属性。
    返回值：
        list[dict]: 前复权行情记录。
    异常：
        RepositoryDataError: 文件缺失、字段不全或解析失败。
    """
    path = _qfq_path(repository)
    if not path.exists():
        raise RepositoryDataError(
            f'前复权数据未就绪：缺少 {QFQ_FILENAME}。请执行 python -m scripts.collect_qfq 生成，'
            f'或确认 checkout 的是完整快照分支')

    try:
        frame = pd.read_csv(path, dtype={'stock_code': str})
    except (OSError, pd.errors.ParserError) as error:
        raise RepositoryDataError(f'前复权数据读取失败：{error}') from error

    missing = [column for column in QFQ_REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise RepositoryDataError('前复权数据字段不全：缺少 ' + ', '.join(missing))
    return frame.to_dict('records')


def load_prices(repository, adjust_type='qfq', stock_codes=None,
                start_date=None, end_date=None):
    """按复权口径加载行情。

    参数：
        repository: 数据访问对象，提供 root 或 get_stock_prices。
        adjust_type (str): 'qfq' 前复权（收益类计算用），'none' 不复权（展示用）。
        stock_codes (list[str] | None): 股票代码列表，None 表示全部。
        start_date (str | None): 起始日期，闭区间，None 表示不限制。
        end_date (str | None): 结束日期，闭区间，None 表示不限制。
    返回值：
        list[dict]: 行情记录，按 stock_code、trade_date 升序。
    异常：
        RepositoryDataError: 前复权数据源不可用。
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


def _latest_financials(rows):
    """每家公司取 report_end 最新的一条财务记录。

    参数：
        rows (list[dict]): get_financials 返回的记录。
    返回值：
        pandas.DataFrame: 每家公司一行的最新财务记录；报告期缺失的记录被剔除。
    """
    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(rows)
    if 'period_end' not in frame.columns or 'stock_code' not in frame.columns:
        return pd.DataFrame()
    # 报告期缺失时 astype(str) 会得到 'None' 并排到最后，会被误当成最新一期。
    frame = frame.dropna(subset=['period_end'])
    if frame.empty:
        return pd.DataFrame()
    frame = frame.copy()
    frame['period_end'] = frame['period_end'].astype(str)
    frame['stock_code'] = frame['stock_code'].astype(str)
    return (frame.sort_values(['stock_code', 'period_end'])
            .groupby('stock_code', as_index=False).tail(1).reset_index(drop=True))


def financial_indicators(repository, stock_codes=None, as_of_date=None):
    """返回每家公司最近一期可用的财务原始指标（C02 的负债率、利润增长率）。

    参数：
        repository: 数据访问对象，需实现 get_financials。
        stock_codes (list[str] | None): 股票代码列表，None 表示全部。
        as_of_date (str | None): 时点，只取该日已披露且已可用的记录；None 表示取最新快照。
    返回值：
        list[dict]: [{'stock_code', 'period_end', 'values': {指标: 小数}}]。
                    net_profit_growth 为财报披露的同比增速（小数），非环比。
    说明：
        当前没有接口直接暴露本函数，它是 V2 特征工程（build_dataset 的财务特征）的复用入口；
        当期截面展示走 financial_profiles()，两者共用同一份最新一期取值逻辑。
    """
    frame = _latest_financials(repository.get_financials(stock_codes, as_of_date))
    if frame.empty:
        return []

    result = []
    for _, row in frame.iterrows():
        values = {metric: _round(row.get(metric)) for metric in PROFILE_METRICS}
        result.append({
            'stock_code': str(row['stock_code']),
            'period_end': str(row['period_end']),
            'values': values,
        })
    return result


def _standardize(series):
    """把一列数值做 z-score 标准化（总体标准差）。

    参数：
        series (pandas.Series): 待标准化数值，允许缺失。
    返回值：
        pandas.Series: 标准化结果；样本不足 2 或标准差为 0 时返回全 None。
    """
    numeric = pd.to_numeric(series, errors='coerce')
    if numeric.notna().sum() < 2:
        return pd.Series([None] * len(numeric), index=numeric.index, dtype=object)
    std = numeric.std(ddof=0)
    if not std or np.isnan(std) or std == 0:
        return pd.Series([None] * len(numeric), index=numeric.index, dtype=object)
    return ((numeric - numeric.mean()) / std).round(OUTPUT_DIGITS)


def _profile_warning(full, standardized):
    """按横截面的实际情况给出画像质量提示。

    参数：
        full (pandas.DataFrame): 全量企业最新一期的财务记录。
        standardized (dict): 各指标的标准化序列；指标列缺失时值为 None。
    返回值：
        str | None: 'insufficient_cross_section'（横截面不足）、
                    'partial_metrics'（个别公司缺个别指标）或 None（完整）。
    """
    if len(full) < 2 or not standardized:
        return 'insufficient_cross_section'
    # 某指标列整体缺失或标准差为 0 时，标准化序列全为 None。
    if any(series is None or series.isna().all() for series in standardized.values()):
        return 'insufficient_cross_section'
    if any(series.isna().any() for series in standardized.values()):
        return 'partial_metrics'
    return None


def financial_profiles(repository, stock_codes=None, as_of_date=None):
    """生成公司财务画像：全量企业横截面 z 值 + 原始值。

    标准化基准固定为「全量企业最新一期」，因此同一公司在任意 stock_codes 子集下结果一致。

    参数：
        repository: 数据访问对象，需实现 get_financials。
        stock_codes (list[str] | None): 需要输出的代码；None 表示全部。
        as_of_date (str | None): 时点，只使用该日可用的财务记录；None 表示取最新快照。
    返回值：
        tuple[list[dict], str | None]: (画像列表, 质量提示)。
            画像元素为 {'stock_code', 'period_end', 'metrics': {z值}, 'values': {原始值}}；
            该时点没有任何可用财报时返回 ([], 'no_financials_available_at_as_of')。
    """
    # 基准必须用全量企业，否则同一公司在不同筛选条件下画像不可比。
    full = _latest_financials(repository.get_financials(None, as_of_date))
    if full.empty:
        # 典型场景：as_of 早于全部财报的 available_from，必须给出可分辨的原因。
        return [], 'no_financials_available_at_as_of'

    standardized = {metric: _standardize(full[metric]) if metric in full.columns else None
                    for metric in PROFILE_METRICS}
    warning = _profile_warning(full, standardized)

    wanted = {str(code) for code in stock_codes} if stock_codes else None
    result = []
    for index, row in full.iterrows():
        code = str(row['stock_code'])
        if wanted is not None and code not in wanted:
            continue
        values = {metric: _round(row.get(metric)) for metric in PROFILE_METRICS}
        if all(value is None for value in values.values()):
            # 三个指标全缺时不输出该公司，避免产生空画像。
            continue
        metrics = {}
        for metric in PROFILE_METRICS:
            series = standardized.get(metric)
            value = None if series is None else series.iloc[index]
            metrics[metric] = None if value is None or pd.isna(value) else round(float(value), OUTPUT_DIGITS)
        result.append({'stock_code': code, 'period_end': str(row['period_end']),
                       'metrics': metrics, 'values': values})
    return sorted(result, key=lambda item: item['stock_code']), warning


# ===== V2：监督学习样本（C05、C09 基础） =====

# 基线特征，全部只使用 t 日收盘及之前可获得的信息。
BASELINE_FEATURES = ('daily_return', 'return_5d', 'return_20d',
                     'volatility_5d', 'volatility_20d',
                     'ma5_ratio', 'ma20_ratio', 'volume_change')

# 标签窗口长度与分类阈值，属实验定义，须写入报告。
LABEL_WINDOW = 5
CLASS_THRESHOLD = -0.05

# 样本表的基础列，顺序固定。
META_COLUMNS = ('stock_code', 'trade_date', 'label_end_date', 'close')


def _stock_dataset(group):
    """为单只股票构造特征列、分类/回归标签与标签窗口结束日期。

    参数：
        group (pandas.DataFrame): 单只股票、按日期升序的行情。
    返回值：
        pandas.DataFrame: 含 META_COLUMNS、BASELINE_FEATURES、label_cls、label_reg。
    """
    part = group.reset_index(drop=True)
    close = part['close'].replace(0, np.nan)
    returns = close / close.shift(1) - 1
    if 'volume' in part.columns:
        volume = part['volume'].replace(0, np.nan)
    else:
        volume = pd.Series(np.nan, index=part.index)

    data = pd.DataFrame({
        'stock_code': part['stock_code'].astype(str),
        'trade_date': part['trade_date'].astype(str),
        'close': close,
        'daily_return': returns,
        'return_5d': close / close.shift(5) - 1,
        'return_20d': close / close.shift(20) - 1,
        'volatility_5d': returns.rolling(5, min_periods=5).std(ddof=1),
        'volatility_20d': returns.rolling(20, min_periods=20).std(ddof=1),
        'ma5_ratio': close.rolling(5, min_periods=5).mean() / close,
        'ma20_ratio': close.rolling(20, min_periods=20).mean() / close,
        'volume_change': volume / volume.shift(1) - 1,
    })

    # 标签窗口为 t+1..t+5：用未来 5 日累计收益判定分类，用其标准差作为回归目标。
    data['label_end_date'] = part['trade_date'].astype(str).shift(-LABEL_WINDOW)
    forward_return = close.shift(-LABEL_WINDOW) / close - 1
    data['label_cls'] = np.where(forward_return.isna(), np.nan,
                                 (forward_return <= CLASS_THRESHOLD).astype(float))

    values = returns.to_numpy(dtype=float)
    forward_volatility = np.full(len(values), np.nan)
    for index in range(len(values) - LABEL_WINDOW):
        window = values[index + 1:index + 1 + LABEL_WINDOW]
        if not np.isnan(window).any():
            forward_volatility[index] = window.std(ddof=1)
    data['label_reg'] = forward_volatility
    return data


def build_feature_table(rows):
    """构造特征与标签表（保留尾部标签未知的行），供训练集构建与在线预测复用。

    参数：
        rows (list[dict]): 行情记录，可含多只股票。
    返回值：
        pandas.DataFrame: 按 stock_code、trade_date 升序的特征与标签表；无数据时返回空表。
    """
    frame = prepare_frame(rows)
    if frame.empty:
        return pd.DataFrame()
    parts = [_stock_dataset(group) for _, group in frame.groupby('stock_code', sort=True)]
    table = pd.concat(parts, ignore_index=True)
    return table.sort_values(['stock_code', 'trade_date']).reset_index(drop=True)


def build_dataset(repository, start_date=None, end_date=None, feature_set='baseline'):
    """构建「公司—交易日」监督学习样本。

    参数：
        repository: 数据访问对象。
        start_date (str | None): 样本起始日期，闭区间；None 表示不限制。
        end_date (str | None): 样本结束日期，闭区间；None 表示不限制。
        feature_set (str): 'baseline' 仅行情特征；'enhanced' 需成员A的事件特征，当前未实现。
    返回值：
        tuple[DataFrame, Series, Series, DataFrame]: (X, y_cls, y_reg, meta)。
            X 列为 BASELINE_FEATURES；meta 含 stock_code、trade_date、label_end_date、close。
    异常：
        ValueError: feature_set 不受支持，或事件特征未就绪。
    """
    if feature_set not in ('baseline', 'enhanced'):
        raise ValueError(f'不支持的 feature_set: {feature_set}')
    if feature_set == 'enhanced':
        # 事件特征依赖成员A的抽取结果；当前覆盖稀疏且未联调，明确不做而不是编造效果。
        raise ValueError('enhanced 特征依赖成员A的事件数据，当前覆盖不足且接口未联调，'
                         '本版本只提供 baseline；原因见 docs/report/C/V2_report_material.md')

    data = build_feature_table(load_prices(repository, 'qfq', None, start_date, end_date))
    if data.empty:
        return (pd.DataFrame(columns=list(BASELINE_FEATURES)),
                pd.Series(dtype=int), pd.Series(dtype=float),
                pd.DataFrame(columns=list(META_COLUMNS)))

    # 标签未知的尾部样本无法监督学习，直接剔除。
    data = data.dropna(subset=['label_end_date', 'label_cls', 'label_reg']).reset_index(drop=True)
    if data.empty:
        return (pd.DataFrame(columns=list(BASELINE_FEATURES)),
                pd.Series(dtype=int), pd.Series(dtype=float),
                pd.DataFrame(columns=list(META_COLUMNS)))

    return (data[list(BASELINE_FEATURES)],
            data['label_cls'].astype(int),
            data['label_reg'].astype(float),
            data[list(META_COLUMNS)])
