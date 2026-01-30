import duckdb
import pandas as pd
import glob
import os

from pathlib import Path
from finetic.common.logging_config import get_logger

class DataLoader:
    def __init__(self, raw_data_dir: str):
        self.raw_data_dir = Path(raw_data_dir)
        self.logger = get_logger("DuckDataLoader")
        # 初始化一个内存中的 DuckDB 连接
        self.con = duckdb.connect(database=':memory:')

    def load_field_as_wide(self, data_type: str, field: str, start_date: str, end_date: str) -> pd.DataFrame:
        # 1. 使用 Python 先获取所有符合条件的文件
        base_pattern = str(self.raw_data_dir / data_type / "**" / "*.parquet")
        all_files = glob.glob(base_pattern, recursive=True)
        
        # 2. 核心：过滤掉 macOS 的隐藏文件
        valid_files = [f for f in all_files if not os.path.basename(f).startswith("._")]
        
        if not valid_files:
            self.logger.warning(f"没有找到有效的 Parquet 文件: {data_type}")
            return pd.DataFrame()

        # 3. 将文件列表作为参数传给 DuckDB
        # DuckDB 支持直接读取 Python 列表中的路径
        sql = f"""
        PIVOT (
            SELECT date, symbol, {field} 
            FROM read_parquet({valid_files})
            WHERE date >= '{start_date}' AND date <= '{end_date}'
        )
        ON symbol
        USING FIRST({field})
        ORDER BY date
        """
        
        try:
            return self.con.execute(sql).df().set_index('date')
        except Exception as e:
            self.logger.error(f"DuckDB 加载失败: {e}")
            return pd.DataFrame()
    
    def load_fields_as_data_dict(self, data_type: str, fields: list, start_date: str, end_date: str) -> pd.DataFrame:
        """
        因子数据
        """
        pass

if __name__ == "__main__":
    loader = DataLoader(raw_data_dir="/Volumes/kinston/finetic/data/raw/")

    # 2. 获取宽表数据字典 (raw_data)
    # 这一步会把硬盘里的几千个小文件聚合成大宽表
    close = loader.load_field_as_wide(
        data_type="cb_daily", 
        field="close",
        start_date="20200101", 
        end_date="20251231"
    )
    print(close)
    # from pathlib import Path
    # p = Path("/Volumes/kinston/finetic/data/raw/cb_daily")
    # files = list(p.glob("**/*.parquet"))
    # print(f"找到文件数量: {len(files)}")
    # if len(files) > 0:
    #     print(f"第一个文件样例: {files[0]}")