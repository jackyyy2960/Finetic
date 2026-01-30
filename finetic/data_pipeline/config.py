from typing import Any

# Tushare的API Token

# 数据存储路径
BASE_OUTPUT_DIR = '/Volumes/kinston/finetic/data/raw'


# 定义使用的数据源
ACTIVE_SOURCE = 'tushare'

# --- 数据收集任务配置 ---
# 你可以在这里定义所有需要执行的数据收集任务
COLLECTION_TASKS: list[dict[str, Any]] = [
    {
        'type': 'stock',
        'time_frame': 'daily',
    },    
    {
        'type': 'cb',
        'time_frame': 'daily',
    },
    {
        'type': 'stock_bak_basic',
        'time_frame': 'daily',
    }
    # {
    #     'source': 'tushare',
    #     'type': 'index',
    #     'time_frame': 'daily',
    #     'codes': ['all'],  # 全量下载所有指数
    #     'start_date': '20230101',
    #     'end_date': '20230131'
    # },
    # {
    #     'source': 'tushare',
    #     'type': 'future',
    #     'time_frame': 'daily',
    #     'codes': ['CU2401.SHF', 'AU2402.SHF'],  # 指定期货合约
    #     'start_date': '20230101',
    #     'end_date': '20231231'
    # }
]