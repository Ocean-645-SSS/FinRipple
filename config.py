"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：环境配置模块
负责人：TODO（成员A姓名）
学号：TODO（成员A学号）
模块功能：集中管理文件/MySQL模式、数据库连接及大模型API等环境变量配置。
对应实验：实验一、实验二
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def load_env_file(env_path=None):
    """加载本地 .env 文件到环境变量（仅补充未设置的键，不覆盖系统环境变量）。

    参数：
        env_path (str | Path | None): .env 文件路径，默认读取项目根目录下的 .env。
    返回值：
        bool: 成功加载返回 True，文件不存在返回 False。
    """
    target = Path(env_path) if env_path else BASE_DIR / '.env'
    if not target.exists():
        return False
    # 优先使用 python-dotenv；若环境未安装则降级为轻量逐行解析，避免启动依赖故障。
    try:
        from dotenv import load_dotenv
        load_dotenv(target, override=False)
        return True
    except ImportError:
        pass
    for raw_line in target.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
    return True


def build_config():
    """根据当前环境变量构造 Flask 配置字典（不在模块导入时自动读取外部连接）。

    参数：
        无。
    返回值：
        dict: 包含数据源、MySQL、LLM 与服务端口等配置项的字典。
    """
    load_env_file()
    data_mode = os.environ.get('DATA_MODE', 'file').strip().lower()
    if data_mode not in ('file', 'mysql'):
        data_mode = 'file'
    raw_data_dir = os.environ.get('DATA_DIR', 'data/sample')
    data_dir = Path(raw_data_dir)
    if not data_dir.is_absolute():
        data_dir = BASE_DIR / data_dir
    return {
        'DATA_MODE': data_mode,
        'DATA_DIR': str(data_dir),
        'MYSQL_HOST': os.environ.get('MYSQL_HOST', '127.0.0.1'),
        'MYSQL_PORT': int(os.environ.get('MYSQL_PORT', '3306')),
        'MYSQL_USER': os.environ.get('MYSQL_USER', 'root'),
        'MYSQL_PASSWORD': os.environ.get('MYSQL_PASSWORD', ''),
        'MYSQL_DATABASE': os.environ.get('MYSQL_DATABASE', 'finripple'),
        'LLM_BASE_URL': os.environ.get('LLM_BASE_URL', '').strip(),
        'LLM_API_KEY': os.environ.get('LLM_API_KEY', '').strip(),
        'LLM_MODEL': os.environ.get('LLM_MODEL', 'gpt-4o-mini').strip(),
        'LLM_TIMEOUT': float(os.environ.get('LLM_TIMEOUT', '25')),
        'FLASK_HOST': os.environ.get('FLASK_HOST', '127.0.0.1'),
        'FLASK_PORT': int(os.environ.get('FLASK_PORT', '5000')),
        'DEBUG': os.environ.get('FLASK_DEBUG', '0').strip().lower() in ('1', 'true', 'yes'),
    }
