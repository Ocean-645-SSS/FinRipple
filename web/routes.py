"""项目名称：FinRipple；模块名称：成员 D 页面路由；负责人：TODO（姓名/学号）；用途：提供分析工作台和契约规定的文件导出接口；对应实验：实验一、实验二。"""
from flask import Blueprint, current_app, jsonify, render_template, request, send_file

bp = Blueprint('web', __name__, template_folder='templates', static_folder='static', static_url_path='/web-assets')


@bp.get('/')
def index():
    """展示前端工作台。参数：无。返回值：HTML 页面响应。"""
    return render_template('index.html')


@bp.get('/api/export')
def export_data():
    """导出当前 Repository 中的数据集。

    参数：dataset、format，以及可选 stock_code、stock_codes（逗号分隔）、start_date、end_date、keyword 查询参数。
    返回值：符合契约的 CSV、Excel 或 JSON 附件；参数错误返回统一 JSON 错误。
    响应头 X-Result-Count 记录导出记录数，便于前端区分空结果与下载失败。
    """
    from web.exporter import build_export

    dataset = (request.args.get('dataset') or '').strip()
    file_format = (request.args.get('format') or '').strip().lower()
    if not dataset or not file_format:
        return jsonify({'code': 400, 'message': 'dataset 和 format 为必填参数', 'data': None}), 400
    try:
        repo = current_app.config.get('DATA_REPOSITORY')
        if repo is None:
            from data_service.repository import FileRepository
            repo = FileRepository(current_app.config.get('DATA_DIR', 'data/sample'))
        payload, content_type, filename, count = build_export(
            repo, dataset, file_format,
            request.args.get('stock_code'), request.args.get('start_date'),
            request.args.get('end_date'), request.args.get('keyword', ''),
            stock_codes=request.args.get('stock_codes'),
        )
    except ValueError as error:
        return jsonify({'code': 400, 'message': str(error), 'data': None}), 400
    except Exception:
        current_app.logger.exception('导出数据失败')
        return jsonify({'code': 500, 'message': '导出失败，请检查数据源和服务日志', 'data': None}), 500
    response = send_file(payload, mimetype=content_type, as_attachment=True,
                         download_name=filename, max_age=0)
    # 空数据集仍是合法下载，用响应头显式告知前端记录数，避免被误判为失败。
    response.headers['X-Result-Count'] = str(count)
    return response
