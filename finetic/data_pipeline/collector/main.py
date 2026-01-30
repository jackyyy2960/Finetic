from pathlib import Path
from finetic.data_pipeline.collector.base_collector import BaseCollector
from finetic.data_pipeline.collector.factorys import CollectorFactory
from finetic.data_pipeline.collector.fetcher_factory import DataFetcherFactory
from finetic.data_pipeline.collector.tushare_collector import TushareCollector
from finetic.data_pipeline.config import TUSHARE_TOKEN, BASE_OUTPUT_DIR, COLLECTION_TASKS
from finetic.data_pipeline.loader.file_manager import FileManager

import pandas as pd
from typing import Any, Union

def get_codes_to_collect(collector: BaseCollector, task: dict[str, Any]) -> Union[list[str], str]:
    """
    根据任务配置获取需要收集的标的代码列表。
    如果 codes 为 'all'，则调用收集器获取所有代码。
    """
    codes_from_task: Union[list[str], str] = task['codes']
    data_type: str = task['type']

    if isinstance(codes_from_task, list) and codes_from_task == ['all']:
        print(f"检测到全量下载指令，正在获取所有 {data_type} 代码列表...")
        if data_type == 'stock':
            return collector.get_all_codes(asset_type='E')
        elif data_type == 'index':
            return collector.get_all_codes(asset_type='I')
        elif data_type == 'future':
            return collector.get_all_codes(asset_type='F')
        else:
            raise ValueError(f"不支持全量下载的数据类型: {data_type}")
    else:
        return codes_from_task

def get_fetch_method(collector: BaseCollector, data_type: str, time_frame: str) -> Any:
    """
    根据任务配置获取数据获取方法。
    """
    fetcher_factory = DataFetcherFactory(collector)
    
    # 在这里注册所有可用的获取方法
    fetcher_factory.register_fetcher('stock', 'daily', collector.get_stock_daily_data)
    fetcher_factory.register_fetcher('index', 'daily', collector.get_index_daily_data)
    fetcher_factory.register_fetcher('future', 'daily', collector.get_future_daily_data)
    
    return fetcher_factory.get_fetcher(data_type, time_frame)

def update_stock_daily_data():
    try:
        CollectorFactory.register_collector('tushare', TushareCollector)
        collector = CollectorFactory.create_collector('tushare', token=TUSHARE_TOKEN)
        file_manager = FileManager(base_data_path=BASE_OUTPUT_DIR)
        fetch_method = get_fetch_method(collector, 'stock', 'daily')
        # 获取今日
        fetch_method(ts_code=None, )


    except Exception as e:
        print(e)

def main_collector_flow():
    """
    主数据收集流程，遍历任务列表并执行。
    """
    try:
        # 注册收集器工厂
        CollectorFactory.register_collector('tushare', TushareCollector)
        
        # 创建 Tushare 收集器实例
        collector = CollectorFactory.create_collector('tushare', token=TUSHARE_TOKEN)
        # 实例化 FileManager
        file_manager = FileManager(base_data_path=BASE_OUTPUT_DIR)
        
        for task in COLLECTION_TASKS:
            source_name: str = task['source']
            data_type: str = task['type']
            time_frame: str = task['time_frame']
            start_date: str = task['start_date']
            end_date: str = task['end_date']
            
            print(f"\n--- 开始执行任务: {source_name}-{data_type}-{time_frame} ---")

            codes_to_collect = get_codes_to_collect(collector, task)
            fetch_method = get_fetch_method(collector, data_type, time_frame)

            for code in codes_to_collect:
                # 获取原始数据
                raw_df: pd.DataFrame = fetch_method(ts_code=code, start_date=start_date, end_date=end_date)
                
                if not raw_df.empty:
                    # 将列名转换为小写以符合规范（Tushare返回的列名通常是大写）
                    raw_df.columns = raw_df.columns.str.lower()
                    
                    # 构造保存路径
                    schema_name: str = f"{data_type}_{time_frame}"
                    output_dir: Path = file_manager.base_data_path / 'data' / schema_name
                    file_path: Path = output_dir / f"{code}.parquet"

                    # 验证并保存数据
                    file_manager.validate_and_save(raw_df, file_path, schema_name)
    
    except Exception as e:
        print(f"数据收集主流程发生错误: {e}")

if __name__ == '__main__':
    # main_collector_flow()
    collector = TushareCollector()
    file_manager = FileManager(base_data_path=BASE_OUTPUT_DIR)
    cb_basic_df = collector.get_cb_basic_data()
    schema_name = 'cb_basic'
    output_dir = file_manager.base_data_path / 'data' / schema_name
    file_path = output_dir / 'cb_basic.parquet'
    file_manager.validate_and_save(cb_basic_df, file_path, schema_name)
    