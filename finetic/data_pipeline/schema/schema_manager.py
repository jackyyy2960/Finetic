import pandas as pd
import numpy as np
import yaml

from pathlib import Path
from typing import Any

class SchemaManager:
    def __init__(self) -> None:
        self.schema = {}
        # pass

    def _load_schema_config(self, schema_name: str) -> dict[str, dict[str, Any]]:
        """
        加载指定数据类型的 YAML 规范文件。
        """
        schema_path = Path(__file__).parent / f'{schema_name}.yaml'
        if not schema_path.exists():
            raise FileNotFoundError(f"Schema file not found at: {schema_path}")
            
        with open(schema_path, 'r', encoding='utf-8') as file:
            schema_config: dict[str, Any] = yaml.safe_load(file)
            if not isinstance(schema_config, dict) or 'fields' not in schema_config:
                raise ValueError(f"Invalid schema format in {schema_path}: 'fields' key missing")
            for _, col_info in schema_config['fields'].items(): # 检查是否没有规范的列定义
                if not all(k in col_info for k in ['type']):
                    raise ValueError(f"Invalid column definition in {schema_path}: missing 'name' or 'type'")
            return schema_config['fields']
    
    def standardize_name(self, df: pd.DataFrame, data_type: str):
        self.schema = self._load_schema_config(data_type)
        present_columns = [col for col in df.columns]
        for col in present_columns:
            if not col in [dic for dic in self.schema]:
                raise ValueError(f"列 {col} 不在规范定义中")
        # 制作重命名字典
        rename_col = dict(zip(present_columns, [self.schema[col].get('rename') if self.schema[col].get('rename') else col for col in present_columns]))
        # 强制转换数据类型
        for col in df.columns:
            col_info:dict = self.schema[col]
            target_type = col_info["type"]
            if target_type == "float32":
                df[col] = pd.to_numeric(df[col], errors='coerce').astype(np.float32)
            elif target_type == "str":
                df[col] = df[col].astype(str)
        # 重命名
        df = df.rename(columns=rename_col)
        return df

            

if __name__ == "__main__":
    schema_mgr = SchemaManager()
    # print(schema_mgr.schema)
    print(schema_mgr.standardize_name(pd.DataFrame(columns=['ts_code', 'trade_date', 'open']), 'stock_daily'))