"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：Flask 应用工厂与系统集成入口
负责人：TODO（成员A姓名）
学号：TODO（成员A学号）
模块功能：创建 Flask 应用、初始化数据访问层、注册各成员 Blueprint 及全局统一错误处理。
对应实验：实验一、实验二
"""
import importlib
import json
from flask import Flask, jsonify
from flask.json.provider import DefaultJSONProvider
from werkzeug.exceptions import HTTPException

from config import build_config
from data_service.repository import FileRepository


class StrictJSONProvider(DefaultJSONProvider):
    """严格 JSON 序列化器，禁止输出 NaN/Infinity 并保留中文字符。"""

    def dumps(self, obj, **kwargs):
        """将对象序列化为合法 JSON 字符串。

        参数：
            obj: 待序列化 Python 对象。
            **kwargs: 透传给 json.dumps 的可选参数。
        返回值：
            str: 不含 NaN/Infinity 的 JSON 文本。
        """
        kwargs.setdefault('ensure_ascii', False)
        # 公共契约明确禁止返回 NaN 或 Infinity，开启严格检查防止静默污染响应。
        kwargs['allow_nan'] = False
        return json.dumps(obj, **kwargs)


def make_api_response(data=None, message='success', status=200):
    """构造符合公共 API 契约的统一 JSON 响应。

    参数：
        data: 业务数据字典或列表，失败时通常为 None。
        message (str): 提示消息。
        status (int): HTTP 状态码，同时写入响应体 code 字段。
    返回值：
        tuple: (Flask Response, int 状态码)。
    """
    return jsonify({'code': status, 'message': message, 'data': data}), status


def _init_repository(app):
    """根据 DATA_MODE 初始化对应的 Repository 实例。

    参数：
        app (Flask): Flask 应用实例。
    返回值：
        FileRepository | MySQLRepository: 符合公共数据访问契约的仓库对象。
    """
    if app.config.get('DATA_REPOSITORY') is not None:
        return app.config['DATA_REPOSITORY']
    mode = str(app.config.get('DATA_MODE', 'file')).lower()
    if mode == 'mysql':
        # 延迟导入 MySQLRepository，保证 V1 文件模式下不触发数据库驱动连接。
        from data_service.database import MySQLRepository
        return MySQLRepository()
    return FileRepository(app.config.get('DATA_DIR', 'data/sample'))


def _register_optional_blueprint(app, module_path, attr='bp'):
    """尝试注册其他成员的可选 Blueprint（模块尚未合并时安全跳过）。

    参数：
        app (Flask): Flask 应用实例。
        module_path (str): Python 模块路径，例如 'analysis.routes'。
        attr (str): Blueprint 变量名，默认 'bp'。
    返回值：
        bool: 注册成功返回 True，模块不存在返回 False。
    """
    try:
        module = importlib.import_module(module_path)
    except ModuleNotFoundError as exc:
        # 仅当目标顶级模块尚不存在时跳过；内部依赖报错仍应向上抛出便于排查。
        root_pkg = module_path.split('.')[0]
        if exc.name in (module_path, root_pkg):
            return False
        raise
    blueprint = getattr(module, attr, None)
    if blueprint is None:
        return False
    app.register_blueprint(blueprint)
    return True


def create_app(config_override=None):
    """Flask 应用工厂：装配配置、数据访问层、各业务模块 Blueprint 与全局错误处理。

    参数：
        config_override (dict | None): 可选配置覆盖字典，常用于测试或指定数据目录。
    返回值：
        Flask: 配置完成的 Flask 应用实例。
    """
    app = Flask(__name__)
    app.json = StrictJSONProvider(app)
    app.config.from_mapping(build_config())
    if config_override:
        app.config.update(config_override)

    # 统一绑定数据访问层，供成员 A、B、C、D 的 Blueprint 共享调用。
    app.config['DATA_REPOSITORY'] = _init_repository(app)

    # 注册成员 B（数据服务）与成员 A（图谱与风险传导）核心 Blueprint。
    from data_service.routes import bp as data_bp
    from risk.routes import bp as risk_bp
    app.register_blueprint(data_bp)
    app.register_blueprint(risk_bp)

    # 预留成员 C（指标与机器学习）与成员 D（前端页面与导出）的无缝集成入口。
    _register_optional_blueprint(app, 'analysis.routes')
    _register_optional_blueprint(app, 'web.routes')

    @app.get('/api/health')
    def health():
        """健康检查接口：返回当前运行模式、已注册模块及 LLM 配置状态（不暴露密钥）。"""
        return make_api_response({
            'service': 'FinRipple',
            'status': 'ok',
            'data_mode': app.config.get('DATA_MODE', 'file'),
            'blueprints': sorted(app.blueprints.keys()),
            'llm_configured': bool(app.config.get('LLM_API_KEY') and app.config.get('LLM_BASE_URL')),
        })

    @app.errorhandler(400)
    def handle_400(error):
        """处理 400 参数错误，返回统一 JSON 格式。"""
        desc = getattr(error, 'description', None) or '请求参数错误'
        return make_api_response(None, str(desc), 400)

    @app.errorhandler(404)
    def handle_404(error):
        """处理 404 资源不存在错误，返回统一 JSON 格式。"""
        desc = getattr(error, 'description', None) or '请求的资源或接口不存在'
        return make_api_response(None, str(desc), 404)

    @app.errorhandler(405)
    def handle_405(error):
        """处理 405 请求方法不支持错误，返回统一 JSON 格式。"""
        return make_api_response(None, '不支持该 HTTP 请求方法', 405)

    @app.errorhandler(HTTPException)
    def handle_http_exception(error):
        """处理其他标准 HTTP 异常，保证 HTTP 状态码与 JSON code 一致。"""
        code = error.code or 500
        return make_api_response(None, error.description or '请求处理失败', code)

    @app.errorhandler(Exception)
    def handle_unexpected_exception(error):
        """兜底处理未捕获异常，记录服务端日志并返回脱敏 500 JSON。"""
        app.logger.exception('未处理的系统异常: %s', error)
        return make_api_response(None, '服务器内部错误', 500)

    return app


if __name__ == '__main__':
    application = create_app()
    application.run(
        host=application.config.get('FLASK_HOST', '127.0.0.1'),
        port=application.config.get('FLASK_PORT', 5000),
        debug=application.config.get('DEBUG', False),
    )
