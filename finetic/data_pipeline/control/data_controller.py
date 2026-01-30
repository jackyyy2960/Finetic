
import pandas as pd

from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timedelta
from finetic.common.logging_config import get_logger
from finetic.data_pipeline.collector.factorys import CollectorFactory
from finetic.data_pipeline.storer.data_storer import SnapshotManager
from finetic.data_pipeline.config import ACTIVE_SOURCE, COLLECTION_TASKS, BASE_OUTPUT_DIR

"""
数据控制中心，管理整个数据提取、数据存储的功能
"""
class DateController:
    def __init__(self, output_dir, max_worker=4) -> None:
        self.output_dir = output_dir    # 设置存储路径
        # 设置数据源
        self.collector = CollectorFactory.create_collector(
            ACTIVE_SOURCE,
        )
        # 设置存储行情快照模块
        self.snapshot_mgr = SnapshotManager(self.output_dir)
        # 设置日志
        self.logger = get_logger("DataController")
        self.max_workers = max_worker  # 可根据系统资源调整并发进程数

    def run_daily_update(self):
        """
        自动化执行增量任务
        将快找行情更新至今天，默认从20150101开始
        """
        today = datetime.now().strftime("%Y%m%d")
        # today = "20260122"

        for task in COLLECTION_TASKS:
            data_type = f"{task['type']}_{task['time_frame']}"
            last_date = self.snapshot_mgr.get_exist_latest_date(data_type)
            start_date = (datetime.strptime(last_date, "%Y%m%d") + timedelta(days=1)).strftime("%Y%m%d")
            
            if start_date > today:
                continue

            # self._fetch_range(data_type, start_date, today)
            # 并行获取&入库
            self._fetch_range_parallel(data_type, start_date, today)

    def _fetch_range(self, data_type: str, start_date: str, end_date: str):
        date_list = pd.date_range(start=start_date, end=end_date).strftime("%Y%m%d")
        for current_date in date_list:
            df = self.collector.get_market_snapshot(data_type, start_date=current_date, end_date=current_date)
            if not df.empty:
                self.snapshot_mgr.save_snapshot(df, data_type)
        return 
    
    def _fetch_range_parallel(self, data_type: str, start_date: str, end_date: str):
        # 设置需要获取数据的日期
        date_list = pd.date_range(start=start_date, end=end_date).strftime("%Y%m%d").tolist()
        self.logger.info(f"开始并行同步 {data_type}，共 {len(date_list)} 天，线程数: {self.max_workers}")
        # 使用进程池
        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交任务
            futures = [
                # 传(func, **kwargs)
                executor.submit(_worker_fetch_and_save, d, data_type, self.output_dir) 
                for d in date_list
            ]
            
            # 处理结果（实时查看进度）
            for future in as_completed(futures):
                result = future.result()
                self.logger.info(result)

def _worker_fetch_and_save(current_date, data_type, output_dir):
    """
    子进程执行的具体任务：负责单日的抓取和存储
    """
    try:
        # 每个进程必须初始化自己的资源，不能从父进程继承 API 连接
        collector = CollectorFactory.create_collector(ACTIVE_SOURCE)
        snapshot_mgr = SnapshotManager(output_dir)
        
        # 执行抓取
        df = collector.get_market_snapshot(data_type, start_date=current_date, end_date=current_date, trade_date=current_date)
        
        if df is not None and not df.empty:
            snapshot_mgr.save_snapshot(df, data_type)
            return f"{current_date} 成功: {len(df)} 条记录"
        return f"{current_date} 无数据"
    except Exception as e:
        return f"{current_date} 失败: {str(e)}"

    

if __name__ == "__main__":
    # 使用多进程加速数据收集入库
    controller = DateController(BASE_OUTPUT_DIR)
    controller.run_daily_update()