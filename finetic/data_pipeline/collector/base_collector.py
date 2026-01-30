from abc import ABC, abstractmethod
import pandas as pd

from finetic.common.logging_config import get_logger
import logging
from typing import Optional

class BaseCollector(ABC):
    """
    抽象基类，定义数据收集器的接口。
    """
    
    def __init__(self):
        """
        初始化 BaseCollector 实例，并获取一个以子类命名的 Logger。
        """
        # 获取子类的类名作为 Logger 名称。例如：'collector.TushareCollector'
        collector_name = self.__class__.__name__
        self.logger: logging.Logger = get_logger(f'collector.{collector_name}')
        
        self.logger.debug(f"Collector {collector_name} 实例初始化完成。")

    @abstractmethod
    def get_all_codes(self, asset_type: str, market: str = '') -> list[str]:
        """
        根据资产类型获取所有标的代码。
        
        Args:
            asset_type (str): 资产类型，例如 'E'（股票）、'I'（指数）、'F'（期货）。
            market (str): 可选参数，用于指定特定市场（如指数的'CSI'、'MSCI'）。
            
        Returns:
            list[str]: 包含所有标的代码的列表，或错误信息字符串。
        """
        pass

    @abstractmethod
    def get_stock_daily_data(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        获取指定股票的日线行情数据。
        
        Args:
            ts_code (str): 股票代码，例如 '000001.SZ'。
            start_date (str): 开始日期，格式 'YYYYMMDD'。
            end_date (str): 结束日期，格式 'YYYYMMDD'。
        
        Returns:
            pd.DataFrame: 包含日线数据的 DataFrame，失败时返回空 DataFrame。
        """
        pass
    
    @abstractmethod
    def get_index_daily_data(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        获取指定指数的日线行情数据。
        
        Args:
            ts_code (str): 指数代码，例如 '000001.SH'。
            start_date (str): 开始日期，格式 'YYYYMMDD'。
            end_date (str): 结束日期，格式 'YYYYMMDD'。
        
        Returns:
            pd.DataFrame: 包含日线数据的 DataFrame，失败时返回空 DataFrame。
        """
        pass

    @abstractmethod
    def get_future_daily_data(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        pass

    def _handle_empty_data(self, df: pd.DataFrame, data_type: str, ts_code: Optional[str]=None) -> pd.DataFrame:
        """
        处理空数据的通用逻辑，打印警告并返回空 DataFrame。
        
        Args:
            df (pd.DataFrame): 查询返回的 DataFrame。
            ts_code (str): 标的代码。
            data_type (str): 数据类型（用于日志）。
        
        Returns:
            pd.DataFrame: 输入的 DataFrame 或空 DataFrame。
        """
        if df.empty:
            self.logger.warning(f"未找到 {data_type} {ts_code} 的数据。")
        else:
            self.logger.info(f"成功获取 {data_type} {ts_code} 的数据，共 {len(df)} 条。")
        return df
    
    def _handle_error(self, e: Exception, ts_code: Optional[str], data_type: str) -> pd.DataFrame:
        """
        处理异常的通用逻辑，打印错误信息并返回空 DataFrame。
        
        Args:
            e (Exception): 捕获的异常。
            ts_code (str): 标的代码。
            data_type (str): 数据类型（用于日志）。
        
        Returns:
            pd.DataFrame: 空 DataFrame。
        """
        self.logger.error(f"获取 {data_type} {ts_code} 数据时发生错误: {e}")
        return pd.DataFrame()
