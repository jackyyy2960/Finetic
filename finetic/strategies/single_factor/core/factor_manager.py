import pandas as pd
import os
import duckdb

from typing import Union, Optional


from factor_base import FactorBase
from config import FACTOR_STORAGE_PATH

from finetic.data_pipeline.loader.data_loader import DataLoader 
from finetic.data_pipeline.storer.data_storer import FactorStorer

"""
P1: 如果我想要提取一个因子，但是在内存中或者数据库中已经存在了，那么就会直接返回，但是时间跟我想要的对不上！！
"""
class FactorManager:
    def __init__(self, raw_data: dict[str, pd.DataFrame]):
        self.raw_data = raw_data
        self.factors: dict[str, FactorBase] = {}
        self.computed_results: dict[str, pd.DataFrame] = {}
        self.factors_path = FACTOR_STORAGE_PATH

    def _get_connection(self):
        return duckdb.connect(database=self.factors_path)

    def register(self, factor_instance: list[FactorBase]) -> None:
        for f in factor_instance:
            self.factors[f.factor_name] = f

    def get_factor(self, name: str, calculate: bool=True) -> pd.DataFrame:
        """
        递归核心函数，如果要取的因子计算过，直接提取
        如果没有，则递归计算dependencies
        """
        # 在原始数据中查找
        if name in self.raw_data:
            return self.raw_data[name]
        if calculate == False:
        # 通过内存缓存查找
            if name in self.computed_results:
                return self.computed_results[name]
            
            # 在磁盘中查找
            df = self.load_from_db(name)
            if df is not None:
                print("--在磁盘中找到因子数据，加载中--")
                self.computed_results[name] = df
                return df
        
        if name not in self.factors:
            raise ValueError(f"因子 {name} 未注册且不在原始数据中。")
        target_factor = self.factors[name]
        dependency_data = {}
        for dep in target_factor.dependency_factors:
            # 递归调用get_factor获取依赖因子数据
            dependency_data[dep] = self.get_factor(dep)
        # 计算目标因子
        result = target_factor.run(dependency_data)
        # 缓存计算结果
        self.computed_results[name] = result
        return result
    
    def save_to_disk(self, name: str, mode: str) -> None:
        """
        将指定因子结果保存到磁盘
        """
        if name not in self.computed_results:
            raise ValueError(f"因子 {name} 尚未计算，无法保存。")
        
        storer = FactorStorer(db_path=self.factors_path)
        storer.save_factor(self.computed_results[name], factor_name=name, if_exists=mode if mode == 'replace' else 'append')

        # path = f"{folder}/{name}.parquet"
        # self.computed_results[name].to_parquet(path)
        # print(f"因子 {name} 已保存到 {path}。")

    def load_from_disk(self, name: str, folder: str) -> Optional[pd.DataFrame]:
        path = f"{folder}/{name}.parquet"
        if os.path.exists(path):
            self.computed_results[name] = pd.read_parquet(path)
            return self.computed_results[name]
        return None

    def load_from_db(self, name: str) -> Optional[pd.DataFrame]:
        with self._get_connection() as con:
            exists = con.execute(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_name = '{name}'").fetchone()[0] > 0 # type: ignore
            if not exists: return None
            sql = f"SELECT * FROM {name}"
            sql += " ORDER BY date"
            
            return con.execute(sql).df().set_index('date')

if __name__ == "__main__":
    from finetic.strategies.single_factor.factors.technical import MomentumFactor, VolumeFactor, CombineFactor
    from finetic.data_pipeline.loader.data_loader import DataLoader
    import numpy as np

    def generate_mock_data():
        dates = pd.date_range("2024-01-01", periods=200)
        tickers = [f"STK_{i:02d}" for i in range(10)]
        
        # 模拟价格：几何布朗运动简化版
        np.random.seed(42)
        price_changes = np.random.normal(0.001, 0.02, size=(200, 10))
        close_prices = pd.DataFrame(100 * (1 + price_changes).cumprod(axis=0), 
                                    index=dates, columns=tickers)
        
        # 模拟成交量：对数正态分布
        volumes = pd.DataFrame(np.random.lognormal(15, 1, size=(200, 10)), 
                            index=dates, columns=tickers)
        
        return {"close": close_prices, "volume": volumes}
    def get_data(start_date, end_date):
        loader = DataLoader(raw_data_dir="/Volumes/kinston/finetic/data/raw/")
        close = loader.load_field_as_wide(
            data_type='stock_daily',
            field='close',
            start_date=start_date,
            end_date=end_date
        )
        volume = loader.load_field_as_wide(
            data_type='stock_daily',
            field='vol',
            start_date=start_date,
            end_date=end_date 
        )
        return {"close": close, "volume": volume}
        
    
    manager = FactorManager(raw_data=get_data('20210101', '20251231'))
    # manager = FactorManager(raw_data=generate_mock_data())
    manager.register([
        MomentumFactor(window=10, name="Alpha_A"),
        VolumeFactor(window=20, name="Alpha_B"),
        CombineFactor(name="Final_Signal")
    ])
    # 3. 触发计算：只需请求最终信号
    print("\n--- 开始计算链条 ---")
    final_signal = manager.get_factor('Final_Signal')
    print(final_signal.iloc[:, :5])  # 打印部分结果
    # manager.save_to_disk(name='Final_Signal', mode='replace')