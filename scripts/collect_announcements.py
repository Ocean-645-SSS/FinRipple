"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：公告采集命令
负责人：待填写
学号：待填写
模块功能：按股票和可选条件采集新浪公开公告 PDF。
对应实验：实验二
"""
import argparse
import json
from data_service.sina_announcements import collect_announcements


def main():
    """解析股票、关键词、日期、页数参数并输出采集结果。"""
    parser = argparse.ArgumentParser()
    parser.add_argument('--code', required=True)
    parser.add_argument('--keyword', default='')
    parser.add_argument('--start')
    parser.add_argument('--end')
    parser.add_argument('--pages', type=int, default=1)
    parser.add_argument('--limit', type=int, default=5)
    args = parser.parse_args()
    result = collect_announcements(args.code, keyword=args.keyword, start_date=args.start, end_date=args.end, max_pages=args.pages, max_items=args.limit)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
