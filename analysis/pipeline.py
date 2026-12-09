"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：模型训练与预测编排
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：串联样本构建、时间划分、三类模型训练、评估与产物保存，并为路由提供薄调用接口。
对应实验：实验二

防泄漏要点（C09）：
1. 所有股票按同一日期切分，训练集只保留 trade_date <= train_end 且标签窗口结束日 label_end_date <= train_end 的样本，
   即标签窗口跨入测试期的样本被删除；
2. 缺失值填充器只在训练集拟合，再用于测试集；
3. 回归的正则强度只在训练集内用时间序列交叉验证选择，测试集不参与调参。
"""
import time
from datetime import date, timedelta

import numpy as np
import pandas as pd
import sklearn
from sklearn.impute import SimpleImputer

from analysis import classification, clustering, evaluation, models, regression
from analysis.features import (BASELINE_FEATURES, LABEL_WINDOW, build_dataset,
                               build_feature_table, load_prices)

# 训练样本下限，低于该值不训练，避免给出无意义的指标。
MIN_TRAIN_SAMPLES = 30

# 预测时向前取多少个自然日的历史，用于计算 20 日窗口类特征。
PREDICT_LOOKBACK_DAYS = 120

# 三类模型的最小测试样本。
MIN_TEST_SAMPLES = 1


def _split_masks(meta, train_end, test_start, test_end):
    """按统一日期切分训练/测试集，并剔除标签窗口跨入测试期的训练样本。

    参数：
        meta (pandas.DataFrame): 含 trade_date、label_end_date。
        train_end (str): 训练集截止日（含）。
        test_start (str): 测试集起始日（含）。
        test_end (str): 测试集截止日（含）。
    返回值：
        tuple[pandas.Series, pandas.Series]: (训练掩码, 测试掩码)。
    """
    trade_date = meta['trade_date'].astype(str)
    label_end = meta['label_end_date'].astype(str)
    train_mask = (trade_date <= train_end) & (label_end <= train_end)
    test_mask = (trade_date >= test_start) & (trade_date <= test_end)
    return train_mask, test_mask


def _build_metadata(run_id, model_type, feature_set, features, params,
                    meta, train_mask, test_mask, metrics, series, elapsed):
    """组装写入 models/ 的元数据。

    参数：
        run_id (str): 训练标识。
        model_type (str): 模型类型。
        feature_set (str): 特征集名称。
        features (list[str]): 特征顺序。
        params (dict): 模型参数。
        meta (pandas.DataFrame): 样本元信息。
        train_mask (pandas.Series): 训练掩码。
        test_mask (pandas.Series): 测试掩码。
        metrics (dict): 评估结果。
        series (dict): 预测序列或聚类分配。
        elapsed (float): 训练耗时（秒）。
    返回值：
        dict: 元数据。
    """
    train_dates = meta.loc[train_mask, 'trade_date']
    test_dates = meta.loc[test_mask, 'trade_date']
    return {
        'run_id': run_id,
        'model_type': model_type,
        'model_version': f'{model_type}-{models.MODEL_SCHEMA_VERSION}',
        'feature_set': feature_set,
        'features': list(features),
        'label': {'window_days': LABEL_WINDOW, 'class_threshold': -0.05,
                  'regression_target': 'std(日收益率[t+1..t+5], ddof=1)'},
        'params': params,
        'sklearn_version': sklearn.__version__,
        'train': {'start': str(train_dates.min()), 'end': str(train_dates.max()),
                  'n_samples': int(train_mask.sum())},
        'test': {'start': str(test_dates.min()), 'end': str(test_dates.max()),
                 'n_samples': int(test_mask.sum())},
        'metrics': metrics,
        'series': series,
        'confusion_matrix': metrics.get('confusion_matrix'),
        'clusters': metrics.get('cluster_sizes'),
        'elapsed_seconds': round(elapsed, 3),
    }


def run_training(repository, model_type, train_end, test_start, test_end,
                 feature_set='baseline', save=True):
    """训练指定模型并保存产物。

    参数：
        repository: 数据访问对象。
        model_type (str): classification / regression / clustering。
        train_end (str): 训练集截止日。
        test_start (str): 测试集起始日。
        test_end (str): 测试集截止日。
        feature_set (str): baseline / enhanced（enhanced 暂不支持）。
        save (bool): 是否写入 models/ 目录；测试时可关闭。
    返回值：
        dict: 训练元数据（含 run_id、metrics、model_version）。
    异常：
        ValueError: 样本不足、样本集单一类别或参数非法。
    """
    if model_type not in models.MODEL_TYPES:
        raise ValueError(f'不支持的 model_type: {model_type}')

    started = time.perf_counter()
    x_all, y_cls, y_reg, meta = build_dataset(repository, feature_set=feature_set)
    if x_all.empty:
        raise ValueError('数据不足以构建训练样本：请确认前复权行情覆盖了所选区间')

    train_mask, test_mask = _split_masks(meta, train_end, test_start, test_end)
    if int(train_mask.sum()) < MIN_TRAIN_SAMPLES:
        raise ValueError(f'训练样本不足：{int(train_mask.sum())} < {MIN_TRAIN_SAMPLES}，请放宽训练区间')
    if int(test_mask.sum()) < MIN_TEST_SAMPLES:
        raise ValueError(f'测试区间没有样本：{test_start} ~ {test_end}')

    run_id = models.new_run_id(model_type)
    features = list(x_all.columns)
    # 缺失值填充只在训练集拟合，随后用于测试集与在线预测。
    imputer = SimpleImputer(strategy='median').fit(x_all[train_mask])
    x_train = imputer.transform(x_all[train_mask])
    x_test = imputer.transform(x_all[test_mask])

    if model_type == 'classification':
        model, params = classification.train(x_train, y_cls[train_mask])
        predicted, probability = classification.predict(model, x_test)
        truth = y_cls[test_mask].to_numpy()
        metrics = evaluation.classification_metrics(truth, predicted, probability)
        metrics['baseline'] = evaluation.majority_baseline(y_cls[train_mask].to_numpy(), truth)
        metrics['feature_importance'] = classification.feature_importance(model, features)
        metrics['probability_calibrated'] = False
        series = {
            'stock_code': meta.loc[test_mask, 'stock_code'].astype(str).tolist(),
            'trade_date': meta.loc[test_mask, 'trade_date'].astype(str).tolist(),
            'y_true': truth.tolist(),
            'y_pred': [int(value) for value in predicted],
            'probability': [round(float(value), 6) for value in probability],
        }
        artifact = {'model': model, 'imputer': imputer, 'features': features,
                    'model_type': model_type}

    elif model_type == 'regression':
        model, params = regression.train(x_train, y_reg[train_mask])
        predicted = regression.predict(model, x_test)
        truth = y_reg[test_mask].to_numpy()
        metrics = evaluation.regression_metrics(truth, predicted)
        # 基线：直接把 t 日的 20 日历史波动率当作预测值。
        baseline_index = features.index('volatility_20d')
        baseline_prediction = x_test[:, baseline_index]
        metrics['baseline'] = evaluation.volatility_baseline(truth, baseline_prediction)
        metrics['target_unit'] = '日波动率(小数)'
        series = {
            'stock_code': meta.loc[test_mask, 'stock_code'].astype(str).tolist(),
            'trade_date': meta.loc[test_mask, 'trade_date'].astype(str).tolist(),
            'y_true': [round(float(value), 6) for value in truth],
            'y_pred': [round(float(value), 6) for value in predicted],
        }
        artifact = {'model': model, 'imputer': imputer, 'features': features,
                    'model_type': model_type}

    else:
        # 聚类使用「公司—月」快照；先在训练集上拟合，再给测试期快照分配簇。
        train_meta = meta.loc[train_mask].reset_index(drop=True)
        train_features = pd.DataFrame(x_train, columns=features)
        snapshots = clustering.build_monthly_snapshots(train_meta, train_features)
        scaler, model, info = clustering.train(snapshots, features)
        params = {'k': info['k'], 'initial_k': info['initial_k'],
                  'random_state': info['random_state'], 'k_selection': info['k_candidates']}

        test_meta = meta.loc[test_mask].reset_index(drop=True)
        test_features = pd.DataFrame(x_test, columns=features)
        test_snapshots = clustering.build_monthly_snapshots(test_meta, test_features)
        assigned = clustering.predict(scaler, model, test_snapshots, features)
        metrics = evaluation.clustering_metrics(
            scaler.transform(test_snapshots[features].to_numpy(dtype=float)),
            assigned, centers=info['centers'])
        metrics['k'] = info['k']
        metrics['k_candidates'] = info['k_candidates']
        metrics['inertia'] = info['inertia']
        metrics['n_clusters'] = len(set(assigned))
        series = {
            'stock_code': test_snapshots['stock_code'].astype(str).tolist(),
            'month': test_snapshots['month'].astype(str).tolist(),
            'cluster_id': [int(value) for value in assigned],
        }
        artifact = {'model': model, 'scaler': scaler, 'imputer': imputer,
                    'features': features, 'model_type': model_type}

    elapsed = time.perf_counter() - started
    metadata = _build_metadata(run_id, model_type, feature_set, features, params,
                               meta, train_mask, test_mask, metrics, series, elapsed)
    if save:
        metadata = models.save_artifact(run_id, artifact, metadata)
    return metadata


def _latest_row(table):
    """取特征表最后一行作为预测输入。

    参数：
        table (pandas.DataFrame): build_feature_table 的输出。
    返回值：
        tuple[pandas.Series, str]: (最后一行, 实际使用的交易日)。
    """
    last = table.sort_values('trade_date').iloc[-1]
    return last, str(last['trade_date'])


def run_prediction(repository, model_type, stock_code, as_of_date, prediction_repository=None):
    """用最近一次训练的模型做单点预测。

    参数：
        repository: 数据访问对象。
        model_type (str): classification / regression / clustering。
        stock_code (str): 已规范化的股票代码。
        as_of_date (str): 预测时点（ISO 日期）。
        prediction_repository: 可选，写入 predictions 的仓库（通常指向 data/runtime）。
    返回值：
        dict: 含 prediction、model_version、as_of_date 等字段。
    异常：
        LookupError: 尚未训练，或该股票无可用行情。
        ValueError: 预测日期超出数据范围。
    """
    if model_type not in models.MODEL_TYPES:
        raise ValueError(f'不支持的 model_type: {model_type}')

    run_id = models.latest_run_id(model_type)
    if not run_id:
        raise LookupError(f'{model_type} 尚未训练，请先调用 /api/ml/train')
    artifact, metadata = models.load_artifact(run_id)

    # 数据范围检查：as_of 晚于该股票最后可用交易日时明确报错，而不是静默外推。
    all_rows = load_prices(repository, 'qfq', [stock_code])
    if not all_rows:
        raise LookupError(f'股票 {stock_code} 没有前复权行情')
    last_available = max(str(row['trade_date']) for row in all_rows)
    if as_of_date > last_available:
        raise ValueError(f'预测日期超出数据范围：{stock_code} 最后可用交易日为 {last_available}')

    start_date = (date.fromisoformat(as_of_date) - timedelta(days=PREDICT_LOOKBACK_DAYS)).isoformat()
    rows = [row for row in all_rows if start_date <= str(row['trade_date']) <= as_of_date]
    table = build_feature_table(rows)
    if table.empty:
        raise LookupError(f'{stock_code} 在 {as_of_date} 之前缺少可用行情，无法构建特征')

    last, used_date = _latest_row(table)
    vector = pd.DataFrame([[last[name] for name in artifact['features']]],
                          columns=artifact['features'])
    x = artifact['imputer'].transform(vector)

    if model_type == 'classification':
        predicted, probability = classification.predict(artifact['model'], x)
        prediction = {'label': int(predicted[0]), 'probability': round(float(probability[0]), 6),
                      'probability_calibrated': False}
    elif model_type == 'regression':
        predicted = regression.predict(artifact['model'], x)
        prediction = {'volatility': round(float(predicted[0]), 6)}
    else:
        month = used_date[:7]
        snapshot = table[table['trade_date'].astype(str).str[:7] == month]
        snapshot_frame = pd.DataFrame([snapshot[artifact['features']].mean()])
        assigned = clustering.predict(artifact['scaler'], artifact['model'],
                                      snapshot_frame, artifact['features'])
        prediction = {'cluster_id': int(assigned[0]), 'month': month}

    result = {
        'prediction': prediction,
        'model_version': metadata['model_version'],
        'as_of_date': used_date,
        'requested_as_of_date': as_of_date,
        'run_id': run_id,
    }
    if prediction_repository is not None:
        prediction_repository.save_predictions([{
            'run_id': run_id,
            'stock_code': stock_code,
            'as_of_date': used_date,
            'model_type': model_type,
            'prediction': prediction,
            'model_version': metadata['model_version'],
        }])
    return result
