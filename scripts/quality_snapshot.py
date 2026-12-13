"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：生成数据质量报告
负责人：待填写
学号：待填写
模块功能：对真实文件快照生成跨类型质量 JSON。
对应实验：实验一、实验二
"""
import json
from pathlib import Path
from data_service.quality_report import summarize
from data_service.repository import FileRepository


def main():
    """读取当前文件样本并写入质量报告；无参数。"""
    root = Path('data/sample')
    result = summarize(FileRepository(root))
    (root / 'data_quality.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('stocks', result['clean_count'], 'financials', result['datasets']['financials']['count'], 'news', result['datasets']['news']['count'], 'documents', result['datasets']['documents']['count'])


if __name__ == '__main__':
    main()
