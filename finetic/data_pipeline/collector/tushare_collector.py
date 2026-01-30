import tushare as ts
import pandas as pd
import time

from typing import Optional
from finetic.common.logging_config import get_logger
from finetic.data_pipeline.collector.base_collector import BaseCollector
from finetic.data_pipeline.env import TUSHARE_TOKEN

class TushareCollector(BaseCollector):
    """
    负责从 Tushare API 获取数据的收集器。
    
    Attributes:
        pro (ts.Pro): Tushare Pro API 实例。
    """
    def __init__(self):
        """
        初始化 TushareCollector 实例。

        Args:
            token (str): 你的 Tushare API token。
        """
        super().__init__()
        ts.set_token(TUSHARE_TOKEN)
        self.pro = ts.pro_api()

    
    def get_stock_daily_data(self, start_date: str, end_date: str, ts_code: Optional[str]=None) -> pd.DataFrame:
        """
        获取指定股票的日线行情数据，获取未复权的数据和复权因子。
        """
        for _ in range(3):  # 重试机制，最多尝试3次
            try:
                df = self.pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
                adjfactor_df = self.pro.adj_factor(ts_code=ts_code, start_date=start_date, end_date=end_date)
                df = df.merge(adjfactor_df, on=['ts_code', 'trade_date'])
                if df.empty:
                    self.logger.warning(f"未找到 {start_date} - {end_date} 的数据。")
                # return self._handle_empty_data(df, ts_code=ts_code, data_type="stock")
            except Exception as e:
                # return self._handle_error(e, ts_code=ts_code, data_type="stock")
                time.sleep(1)  # 等待1秒后重试
            else:
                self.logger.info(f"成功获取 {start_date} - {end_date} 的数据，共 {len(df)} 条。")
                return df
        return pd.DataFrame()

    def get_index_daily_data(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        获取指定指数的日线行情数据。
        """
        try:
            df = self.pro.index_daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
            return self._handle_empty_data(df, ts_code, "指数")
        except Exception as e:
            return self._handle_error(e, ts_code, "指数")

    def get_future_daily_data(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """
        获取指定期货的日线行情数据。
        
        Args:
            ts_code (str): 期货合约代码，例如 'CU2401.SHF'。
            start_date (str): 开始日期，格式 'YYYYMMDD'。
            end_date (str): 结束日期，格式 'YYYYMMDD'。
        """
        try:
            df = self.pro.fut_daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
            return self._handle_empty_data(df, ts_code, "期货")
        except Exception as e:
            return self._handle_error(e, ts_code, "期货")

    def get_cb_basic_data(self) -> pd.DataFrame:
        """
        获取可转债的基本信息数据。
        
        Returns:
            pd.DataFrame: 包含可转债基本信息的数据框。
        """
        try:
            df = self.pro.cb_basic(fields="ts_code,bond_short_name,stk_code,stk_short_name,list_date,delist_date," \
            "maturity, maturity_put_price,issue_size, value_date, maturity_date, pay_per_year, conv_start_date,"
            "conv_stop_date, put_clause, call_clause, reset_clause, rate_clause")
            df.columns
            return self._handle_empty_data(df, "可转债基本信息", "可转债")
        except Exception as e:
            return self._handle_error(e, "可转债基本信息", "可转债")
        
    def get_cb_daily_data(self, ts_code: Optional[str], start_date: str, end_date: str) -> pd.DataFrame:
        """
        获取指定可转债的日线行情数据。
        
        Args:
            ts_code (str): 可转债代码，例如 '127017.SZ'。
            start_date (str): 开始日期，格式 'YYYYMMDD'。
            end_date (str): 结束日期，格式 'YYYYMMDD'。
        """
        for _ in range(3):  # 重试机制，最多尝试3次
            try:
                df = self.pro.cb_daily(ts_code=ts_code, start_date=start_date, end_date=end_date, 
                                       fields='ts_code, trade_date, open, high, low, close, pre_close, volume, amount, '
                                       'bond_value, bond_over_rate, cb_value, cb_over_rate')
                if df.empty:
                    self.logger.warning(f"未找到 {start_date} - {end_date} 的数据。")
            except Exception as e:
                time.sleep(1)  # 等待1秒后重试
                # return self._handle_error(e, ts_code, "可转债")
            else:
                self.logger.info(f"成功获取 {start_date} - {end_date} 的数据，共 {len(df)} 条。")
                return df
        return pd.DataFrame()

    def get_all_codes(self, asset_type: str, market: str = '') -> list[str]:
        """
        根据资产类型获取所有标的代码。

        Args:
            asset_type (str): 资产类型，例如 'E'（股票）、'I'（指数）、'F'（期货）。
            market (str): 可选参数，用于指定特定市场（如指数的'CSI'、'MSCI'）。
            
        Returns:
            list[str]: 包含所有标的代码的列表。
        
        Raises:
            ValueError: 如果 asset_type 不支持。
        """
        try:
            df = pd.DataFrame()
            if asset_type == 'E':  # 'E' 代表股票
                df = self.pro.stock_basic(exchange='', list_status='L', fields='ts_code')
            elif asset_type == 'I':  # 'I' 代表指数
                df = self.pro.index_basic(market=market, fields='ts_code')
            elif asset_type == 'F':  # 'F' 代表期货
                df = self.pro.fut_basic(exchange='CFFEX', fields='ts_code') # 示例：中金所期货
            else:
                raise ValueError(f"不支持的资产类型: {asset_type}")

            if df.empty:
                self.logger.warning(f"未获取到资产类型 {asset_type} 的代码列表。")
                return []
            
            codes = df['ts_code'].tolist()
            self.logger.info(f"成功获取 {len(codes)} 个 {asset_type} 类型的所有代码。")
            return codes
        except Exception as e:
            self.logger.error(f"获取所有代码列表时发生错误: {e}")
            return []
        
    def get_stock_bak_basic(self, trade_date):
        try:
            for _ in range(3):
                fields = "trade_date,ts_code,name,industry,pe,turn_over,float_share,total_share"
                df = self.pro.bak_basic(trade_date=trade_date, fields=fields)
        except Exception as e:
            time.sleep(1)
        else:
            return df

        
    def get_market_snapshot(self, data_type, start_date=None, end_date=None, trade_date=None):
        if data_type == 'stock_daily':
            return self.get_stock_daily_data(ts_code=None, start_date=start_date, end_date=end_date)
        elif data_type == 'cb_daily':
            return self.get_cb_daily_data(ts_code=None, start_date=start_date, end_date=end_date)
        elif data_type == 'stock_bak_basic_daily':
            return self.get_stock_bak_basic(trade_date)
    
if __name__ == "__main__":
    # 示例用法
    collector = TushareCollector()
    # stock_codes = collector.get_all_codes(asset_type='F')
    # print(stock_codes[:5])  # 打印前5个股票代码

    stock_data = collector.get_stock_daily_data(ts_code=None, start_date='20251231', end_date='20251231')
    # print(stock_data.head())
    # print(stock_data.tail())

    # index_data = collector.get_index_daily_data(ts_code='000001.SH', start_date='20230101', end_date='20231231')
    # print(index_data.head())

    # future_data = collector.get_future_daily_data(ts_code='CU2401.SHF', start_date='20230101', end_date='20231231')
    # print(future_data.head())
    # pro = ts.pro_api(TUSHARE_TOKEN)
    # df = pro.cb_daily(start_date='20230106', end_date='20230106')
    # df = collector.get_cb_daily_data(ts_code='127017.SZ', start_date='20230101', end_date='20231231')
    # adj_df = pro.adj_factor(trade_date='20250120')
    # daily_df = pro.daily(trade_date='20250120')
    # daily_df_1 = daily_df.merge(adj_df, on=['ts_code', 'trade_date'])
    # print(daily_df_1)
    # df = collector.get_market_snapshot('stock_bak_basic_daily', trade_date='20170120')
    # df = collector.get_stock_bak_basic(trade_date="20260120")
    # df = collector.pro.bak_basic(trade_date='20170120', fields='trade_date,ts_code,name,industry,pe')
    print(stock_data)