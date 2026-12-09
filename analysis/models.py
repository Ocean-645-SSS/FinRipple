"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：模型产物存储
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：保存与读取 joblib 模型、特征顺序、训练区间、参数与评估元数据。
对应实验：实验二

约束：只加载本模块自己写入 models/ 的产物；run_id 必须匹配固定格式，
避免通过构造 run_id 读取任意路径下的文件（不加载来源不可信的 joblib）。
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4

# 模型目录：默认是项目根目录下的 models/，与启动时的工作目录无关；
# 可用环境变量 MODEL_DIR 覆盖，部署时指向持久化目录。
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = Path(os.environ.get('MODEL_DIR') or (BASE_DIR / 'models'))

# 支持的模型类型。
MODEL_TYPES = ('classification', 'regression', 'clustering')

# 产物格式版本，写入每个元数据文件。
MODEL_SCHEMA_VERSION = '1.0.0'

# run_id 形如 classification-20261209143000-a1b2c3，严格匹配以防路径穿越。
RUN_ID_PATTERN = re.compile(r'^[a-z]+-\d{14}-[0-9a-f]{6}$')

# 各模型类型最近一次成功训练的索引文件。
LATEST_INDEX = 'latest.json'


def model_directory():
    """返回模型目录，不存在时创建。

    返回值：
        pathlib.Path: 模型产物目录。
    """
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    return MODEL_DIR


def new_run_id(model_type):
    """生成一次训练的唯一标识。

    参数：
        model_type (str): 模型类型。
    返回值：
        str: 形如 classification-20261209143000-a1b2c3 的标识。
    """
    if model_type not in MODEL_TYPES:
        raise ValueError(f'不支持的模型类型: {model_type}')
    return f'{model_type}-{datetime.now():%Y%m%d%H%M%S}-{uuid4().hex[:6]}'


def _artifact_paths(run_id):
    """把 run_id 解析为 (模型文件, 元数据文件)，并校验其合法性。

    参数：
        run_id (str): 训练标识。
    返回值：
        tuple[pathlib.Path, pathlib.Path]: (joblib 文件, json 文件)。
    异常：
        ValueError: run_id 格式非法。
    """
    if not RUN_ID_PATTERN.match(str(run_id)):
        raise ValueError('run_id 格式非法')
    directory = model_directory().resolve()
    model_path = (directory / f'{run_id}.joblib').resolve()
    meta_path = (directory / f'{run_id}.json').resolve()
    # 二次校验：解析后的路径必须仍在模型目录内。
    if model_path.parent != directory or meta_path.parent != directory:
        raise ValueError('run_id 指向模型目录之外的路径')
    return model_path, meta_path


def save_artifact(run_id, artifact, metadata):
    """保存模型与元数据。

    参数：
        run_id (str): 训练标识。
        artifact (dict): 需要 joblib 序列化的内容（模型、标准化器、特征顺序等）。
        metadata (dict): 需要以 JSON 保存的评估与训练信息。
    返回值：
        dict: 实际写入的元数据（已补充路径与时间戳）。
    """
    import joblib  # 惰性导入：未安装 sklearn/joblib 时应用仍可启动，仅 ML 接口返回 503。

    model_path, meta_path = _artifact_paths(run_id)
    joblib.dump(artifact, model_path)

    record = dict(metadata)
    record.setdefault('run_id', run_id)
    record.setdefault('schema_version', MODEL_SCHEMA_VERSION)
    record.setdefault('created_at', datetime.now().astimezone().isoformat(timespec='seconds'))
    record['artifact_path'] = str(model_path.as_posix())
    meta_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')

    _update_latest(record['model_type'], run_id)
    return record


def load_artifact(run_id):
    """读取模型与元数据。

    参数：
        run_id (str): 训练标识。
    返回值：
        tuple[dict, dict]: (joblib 中的对象, 元数据)。
    异常：
        ValueError: run_id 非法。
        FileNotFoundError: 产物不存在。
    """
    import joblib  # 惰性导入，理由同 save_artifact。

    model_path, meta_path = _artifact_paths(run_id)
    if not model_path.exists() or not meta_path.exists():
        raise FileNotFoundError(f'未找到训练产物: {run_id}')
    artifact = joblib.load(model_path)
    metadata = json.loads(meta_path.read_text(encoding='utf-8'))
    return artifact, metadata


def load_metadata(run_id):
    """只读取元数据（评估接口用）。

    参数：
        run_id (str): 训练标识。
    返回值：
        dict: 元数据。
    异常：
        FileNotFoundError: 元数据不存在。
    """
    _, meta_path = _artifact_paths(run_id)
    if not meta_path.exists():
        raise FileNotFoundError(f'未找到评估记录: {run_id}')
    return json.loads(meta_path.read_text(encoding='utf-8'))


def _update_latest(model_type, run_id):
    """更新「某类型最近一次训练」索引。

    参数：
        model_type (str): 模型类型。
        run_id (str): 训练标识。
    返回值：
        无。
    """
    index_path = model_directory() / LATEST_INDEX
    index = {}
    if index_path.exists():
        try:
            index = json.loads(index_path.read_text(encoding='utf-8'))
        except json.JSONDecodeError:
            index = {}
    index[model_type] = run_id
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')


def latest_run_id(model_type):
    """返回某类型最近一次训练的 run_id。

    参数：
        model_type (str): 模型类型。
    返回值：
        str | None: run_id；尚未训练过时返回 None。
    """
    index_path = MODEL_DIR / LATEST_INDEX
    if not index_path.exists():
        return None
    try:
        index = json.loads(index_path.read_text(encoding='utf-8'))
    except json.JSONDecodeError:
        return None
    return index.get(model_type)
