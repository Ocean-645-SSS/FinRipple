"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：模型评估
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：计算分类、回归、聚类的评估指标，并把结果整理成可 JSON 序列化的结构。
对应实验：实验二

约束：指标只由真实预测值与真实标签计算，样本不足或类别缺失时返回 None，不编造数值。
"""
import numpy as np
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, mean_absolute_error,
                             mean_squared_error, precision_score, r2_score, recall_score,
                             roc_auc_score, silhouette_score)

# 输出精度
OUTPUT_DIGITS = 6


def to_builtin(value):
    """把 numpy / pandas 标量转成可 JSON 序列化的 Python 原生类型。

    参数：
        value: 任意标量或数组。
    返回值：
        int/float/str/None: 无法识别时返回 None。
    """
    if value is None:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        number = float(value)
        return None if not np.isfinite(number) else round(number, OUTPUT_DIGITS)
    if isinstance(value, (np.ndarray,)):
        return [to_builtin(item) for item in value.tolist()]
    if isinstance(value, (list, tuple)):
        return [to_builtin(item) for item in value]
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        # sklearn 多数指标返回 Python float，同样收敛到统一精度。
        return None if not np.isfinite(value) else round(value, OUTPUT_DIGITS)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return value
    return None


def classification_metrics(y_true, y_pred, y_prob=None):
    """计算分类指标。

    参数：
        y_true (array-like): 真实标签（0/1）。
        y_pred (array-like): 预测标签。
        y_prob (array-like | None): 正类概率，用于 ROC-AUC。
    返回值：
        dict: accuracy、precision、recall、f1、roc_auc、confusion_matrix、positive_rate。
              测试集只有一个类别时 roc_auc 为 None（不可用），不做近似。
    """
    y_true = np.asarray(y_true).astype(int)
    y_pred = np.asarray(y_pred).astype(int)
    result = {
        'accuracy': to_builtin(accuracy_score(y_true, y_pred)),
        'precision': to_builtin(precision_score(y_true, y_pred, zero_division=0)),
        'recall': to_builtin(recall_score(y_true, y_pred, zero_division=0)),
        'f1': to_builtin(f1_score(y_true, y_pred, zero_division=0)),
        'confusion_matrix': to_builtin(confusion_matrix(y_true, y_pred, labels=[0, 1])),
        'n_samples': int(len(y_true)),
        'positive_rate': to_builtin(float(y_true.mean()) if len(y_true) else None),
        'roc_auc': None,
    }
    if y_prob is not None and len(np.unique(y_true)) > 1:
        result['roc_auc'] = to_builtin(roc_auc_score(y_true, np.asarray(y_prob, dtype=float)))
    return result


def majority_baseline(y_train, y_test):
    """多数类基线：全部预测为训练集多数类。

    参数：
        y_train (array-like): 训练集标签。
        y_test (array-like): 测试集真实标签。
    返回值：
        dict: {'majority_class', 'accuracy', 'f1'}；训练集为空时返回 None。
    """
    y_train = np.asarray(y_train).astype(int)
    y_test = np.asarray(y_test).astype(int)
    if len(y_train) == 0 or len(y_test) == 0:
        return None
    values, counts = np.unique(y_train, return_counts=True)
    majority = int(values[int(np.argmax(counts))])
    prediction = np.full(len(y_test), majority)
    return {
        'name': 'majority_class',
        'majority_class': majority,
        'accuracy': to_builtin(accuracy_score(y_test, prediction)),
        'f1': to_builtin(f1_score(y_test, prediction, zero_division=0)),
    }


def regression_metrics(y_true, y_pred):
    """计算回归指标。

    参数：
        y_true (array-like): 真实日波动率。
        y_pred (array-like): 预测日波动率。
    返回值：
        dict: mae、rmse、r2、n_samples；样本少于 2 时 r2 为 None。
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    result = {
        'mae': to_builtin(mean_absolute_error(y_true, y_pred)),
        'rmse': to_builtin(float(np.sqrt(mean_squared_error(y_true, y_pred)))),
        'r2': None,
        'n_samples': int(len(y_true)),
    }
    if len(y_true) >= 2 and len(np.unique(y_true)) > 1:
        result['r2'] = to_builtin(r2_score(y_true, y_pred))
    return result


def volatility_baseline(y_true, baseline_pred):
    """回归基线：直接以历史 20 日波动率作为预测值。

    参数：
        y_true (array-like): 真实日波动率。
        baseline_pred (array-like): 历史波动率（t 日 vol20）。
    返回值：
        dict: 与回归指标同结构，另加 name 字段。
    """
    metrics = regression_metrics(y_true, baseline_pred)
    metrics['name'] = 'historical_volatility_20d'
    return metrics


def clustering_metrics(features, labels, centers=None):
    """计算聚类指标（轮廓系数与簇规模）。

    参数：
        features (array-like): 标准化后的样本特征矩阵。
        labels (array-like): 簇编号。
        centers (array-like | None): 簇中心，原始特征空间。
    返回值：
        dict: silhouette、cluster_sizes、centers；簇数不足 2 时 silhouette 为 None。
    """
    features = np.asarray(features, dtype=float)
    labels = np.asarray(labels).astype(int)
    unique = np.unique(labels)
    result = {
        'silhouette': None,
        'cluster_sizes': {str(int(cluster)): int((labels == cluster).sum()) for cluster in unique},
        'centers': to_builtin(np.asarray(centers)) if centers is not None else None,
        'n_samples': int(len(labels)),
    }
    if 2 <= len(unique) < len(labels):
        result['silhouette'] = to_builtin(silhouette_score(features, labels))
    return result
