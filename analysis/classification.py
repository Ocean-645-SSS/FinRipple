"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：分类模型
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：用随机森林预测未来 5 个交易日累计跌幅是否达到阈值，输出标签与未校准概率。
对应实验：实验二

说明：输出概率未经概率校准（未做 Platt / Isotonic），响应与报告中必须注明「未校准」。
"""
import numpy as np
from sklearn.ensemble import RandomForestClassifier

# 初始参数，写入报告；调整须在报告中记录。
DEFAULT_PARAMS = {
    'n_estimators': 100,
    'max_depth': 8,
    'random_state': 42,
    'class_weight': 'balanced',
}

# 正类（显著下跌）的标签值。
POSITIVE_LABEL = 1


def train(x_train, y_train):
    """训练随机森林分类器。

    参数：
        x_train (array-like): 训练特征矩阵。
        y_train (array-like): 训练标签（0/1）。
    返回值：
        tuple[RandomForestClassifier, dict]: (模型, 实际使用的参数)。
    异常：
        ValueError: 训练集只有一个类别，无法训练二分类器。
    """
    labels = np.unique(np.asarray(y_train).astype(int))
    if len(labels) < 2:
        raise ValueError('训练集只有一个类别，无法训练分类器：请扩大训练区间或检查标签阈值')

    model = RandomForestClassifier(**DEFAULT_PARAMS)
    model.fit(x_train, y_train)
    return model, dict(DEFAULT_PARAMS)


def predict(model, x):
    """预测标签与正类概率。

    参数：
        model (RandomForestClassifier): 已训练模型。
        x (array-like): 特征矩阵。
    返回值：
        tuple[np.ndarray, np.ndarray]: (标签数组, 正类未校准概率数组)。
    """
    labels = model.predict(x)
    classes = list(model.classes_)
    if POSITIVE_LABEL in classes:
        probability = model.predict_proba(x)[:, classes.index(POSITIVE_LABEL)]
    else:
        probability = np.zeros(len(labels), dtype=float)
    return labels, probability


def feature_importance(model, features):
    """按特征名返回重要性，便于报告解释。

    参数：
        model (RandomForestClassifier): 已训练模型。
        features (list[str]): 特征名，顺序须与训练矩阵一致。
    返回值：
        list[dict]: [{'feature': 名称, 'importance': 数值}]，按重要性降序。
    """
    importances = model.feature_importances_
    pairs = sorted(zip(features, importances), key=lambda item: item[1], reverse=True)
    return [{'feature': name, 'importance': round(float(value), 6)} for name, value in pairs]
