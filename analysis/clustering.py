"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：聚类模型
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：对公司—月特征快照做标准化与 KMeans 聚类，输出簇编号、簇中心与轮廓系数。
对应实验：实验二

说明：聚类是对公司—月特征画像分组，不是未来收益预测；对新样本用 predict 分配簇。
"""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

# 候选簇数与初始值，写入报告；k 在训练区间内按轮廓系数选择。
K_CANDIDATES = (2, 3, 4, 5)
INITIAL_K = 3
RANDOM_STATE = 42


def build_monthly_snapshots(meta, features):
    """把「公司—交易日」样本聚合成「公司—月份」快照。

    参数：
        meta (pandas.DataFrame): 含 stock_code、trade_date。
        features (pandas.DataFrame): 与 meta 行对齐的特征矩阵。
    返回值：
        pandas.DataFrame: 含 stock_code、month 与各特征月均值。
    """
    frame = meta.reset_index(drop=True).copy()
    frame['month'] = frame['trade_date'].astype(str).str[:7]
    merged = pd.concat([frame, features.reset_index(drop=True)], axis=1)
    columns = list(features.columns)
    return merged.groupby(['stock_code', 'month'], as_index=False)[columns].mean()


def train(snapshots, feature_names, k_candidates=K_CANDIDATES):
    """标准化快照并按轮廓系数选择 k，训练 KMeans。

    参数：
        snapshots (pandas.DataFrame): build_monthly_snapshots 的输出。
        feature_names (list[str]): 参与聚类的特征列。
        k_candidates (tuple[int]): 候选簇数。
    返回值：
        tuple[StandardScaler, KMeans, dict]: (标准化器, 模型, 训练信息)。
    异常：
        ValueError: 快照样本过少，无法聚类。
    """
    matrix = snapshots[list(feature_names)].to_numpy(dtype=float)
    if len(matrix) < 2:
        raise ValueError('公司—月快照样本不足，无法聚类')

    scaler = StandardScaler().fit(matrix)
    scaled = scaler.transform(matrix)

    best_model, best_score, candidates = None, None, []
    for k in k_candidates:
        if k >= len(scaled):
            continue
        model = KMeans(n_clusters=k, n_init=10, random_state=RANDOM_STATE).fit(scaled)
        labels = model.labels_
        score = (float(silhouette_score(scaled, labels))
                 if len(np.unique(labels)) > 1 else None)
        candidates.append({'k': int(k), 'silhouette': score, 'inertia': float(model.inertia_)})
        if score is not None and (best_score is None or score > best_score):
            best_model, best_score = model, score

    if best_model is None:
        raise ValueError('候选簇数均不可用（样本过少或全部落入同一簇）')

    info = {
        'k': int(best_model.n_clusters),
        'initial_k': INITIAL_K,
        'k_candidates': candidates,
        'random_state': RANDOM_STATE,
        # 簇中心还原到原始特征尺度，便于解释。
        'centers': scaler.inverse_transform(best_model.cluster_centers_).round(6).tolist(),
        'inertia': float(best_model.inertia_),
        'n_snapshots': int(len(matrix)),
    }
    return scaler, best_model, info


def predict(scaler, model, snapshots, feature_names):
    """给新快照分配簇编号。

    参数：
        scaler (StandardScaler): 训练时的标准化器。
        model (KMeans): 训练好的 KMeans。
        snapshots (pandas.DataFrame): 待分配的快照。
        feature_names (list[str]): 参与聚类的特征列。
    返回值：
        np.ndarray: 簇编号数组。
    """
    matrix = snapshots[list(feature_names)].to_numpy(dtype=float)
    return model.predict(scaler.transform(matrix))
