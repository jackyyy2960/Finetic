import pandas as pd
import duckdb
from pathlib import Path
from datetime import datetime, timedelta

from finetic.data_pipeline.schema.schema_manager import SchemaManager

class SnapshotManager:
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.schema_mgr = SchemaManager()

    def get_exist_latest_date(self, data_type: str) -> str:
        """
        扫描目录，获取指定类型数据的本地最新日期
        文件结构示例：data/raw/stock_daily/20250120.parquet
        """
        path = self.base_path / data_type
        if not path.exists():
            return "20170101" # 如果目录不存在则返回默认起始日期
        
        all_files = list(path.glob("**/*.parquet"))
        if not all_files:
            return "20170101"
        
        dates = [f.stem for f in all_files if f.stem.isdigit()]
        return max(dates) if dates else "20170101"
    
    def save_snapshot(self, df: pd.DataFrame, data_type: str):
        if df.empty:
            return 
        
        df = self.schema_mgr.standardize_name(df, data_type)
        for date_str, group in df.groupby('date'):
            save_dir = self.base_path / data_type
            save_dir.mkdir(parents=True, exist_ok=True)
            file_path = save_dir / f"{date_str}.parquet"
            group.to_parquet(file_path, index=False, compression='snappy')

class FactorStorer:
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.con = duckdb.connect(database=str(self.db_path))

    def save_factor(self, df: pd.DataFrame, factor_name: str, if_exists: str = 'replace'):
        """
        将因子数据保存到 DuckDB 数据库中
        """
        if df.empty:
            return
        
        temp_df = df.reset_index(names='date').astype({'date': str})
        if if_exists == 'replace':
            self.con.execute(f"DROP TABLE IF EXISTS {factor_name}")
            self.con.execute(f"CREATE TABLE {factor_name} AS SELECT * FROM temp_df")
        elif if_exists == 'append':
            # 增量追加逻辑
            exists = self.con.execute(f"""
                    SELECT count(*) FROM information_schema.tables 
                    WHERE table_name = '{factor_name}'
                """).fetchone()[0] # type: ignore
            if not exists:
                self.con.execute(f"CREATE TABLE {factor_name} AS SELECT * FROM temp_df")
            else:
                existing_col = set(self.con.execute(f"DESCRIBE {factor_name}").df()['column_name'].tolist())
                new_col = set(temp_df.columns) - existing_col
                for col in new_col:
                    self.con.execute(f"ALTER TABLE {factor_name} ADD COLUMN \"{col}\" VARCHAR")
                
                # 4. 增量写入：去重
                existing_dates = self.con.execute(f"SELECT date FROM {factor_name}").df()['date'].tolist()
                incremental_data = temp_df[~temp_df['date'].isin(existing_dates)]

                if not incremental_data.empty:
                    self.con.execute(f"INSERT INTO {factor_name} SELECT * FROM incremental_data")

    def close(self):
        self.con.close()