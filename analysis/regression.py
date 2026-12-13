"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：回归模型
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：用 Ridge 回归预测未来 5 个交易日的日收益率标准差（日波动率）。
对应实验：实验二

说明：正则强度 alpha 只在训练区间内用时间序列交叉验证选择，测试集不参与调参。
"""
import numpy as np
from sklearn.linear_model import Ridge, RidgeCV
from sklearn.model_selection import TimeSeriesSplit

# 候选正则强度与交叉验证折数，写入报告。
ALPHAS = (0.1, 1.0, 10.0, 100.0)
CV_SPLITS = 3

# 样本过少时不做交叉验证，退回固定 alpha。
MIN_SAMPLES_FOR_CV = 12
FALLBACK_ALPHA = 1.0


def train(x_train, y_train):
    """训练 Ridge 回归模型。

    参数：
        x_train (array-like): 训练特征矩阵。
        y_train (array-like): 训练目标（日波动率小数）。
    返回值：
        tuple[object, dict]: (模型, 参数记录)。
    """
    count = len(np.asarray(y_train))
    if count >= MIN_SAMPLES_FOR_CV:
        # 时间序列交叉验证，避免随机打乱造成未来信息泄漏。
        model = RidgeCV(alphas=ALPHAS, cv=TimeSeriesSplit(n_splits=CV_SPLITS))
        model.fit(x_train, y_train)
        params = {'alpha': float(model.alpha_), 'alphas': list(ALPHAS),
                  'cv': f'TimeSeriesSplit({CV_SPLITS})'}
    else:
        model = Ridge(alpha=FALLBACK_ALPHA)
        model.fit(x_train, y_train)
        params = {'alpha': FALLBACK_ALPHA, 'alphas': list(ALPHAS),
                  'cv': 'none(样本不足，取固定 alpha)'}
    return model, params


def predict(model, x):
    """预测日波动率。

    参数：
        model: 已训练模型。
        x (array-like): 特征矩阵。
    返回值：
        np.ndarray: 预测的日波动率（小数）；负值截断为 0。
    """
    return np.clip(model.predict(x), 0.0, None)
