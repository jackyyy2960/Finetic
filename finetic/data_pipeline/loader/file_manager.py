import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import yaml
from pathlib import Path
from typing import Any, Union, Callable, Optional

from finetic.common.logging_config import get_logger

# 映射 Pandas/Numpy 类型到 PyArrow 类型
PANDAS_TO_PYARROW_TYPES: dict[str, pa.DataType] = {
    'datetime64[ns]': pa.timestamp('ns'),
    'string': pa.string(),
    'float64': pa.float64(),
    'float32': pa.float32(),
    'int64': pa.int64(),
    'int32': pa.int32(),
    'bool': pa.bool_(),
    'int': pa.int64(),
}

# Pandas 类型转换函数映射
PANDAS_TYPE_CONVERTERS: dict[str, Callable] = {
    'datetime64[ns]': lambda x: pd.to_datetime(x, format='%Y%m%d', errors='coerce'),
    'string': lambda x: x.astype('string'),
    'float64': lambda x: pd.to_numeric(x, errors='coerce').astype('float64'),
    'float32': lambda x: pd.to_numeric(x, errors='coerce').astype('float32'),
    'int64': lambda x: pd.to_numeric(x, errors='coerce').astype('Int64'),  # 使用 Nullable Int64
    'int32': lambda x: pd.to_numeric(x, errors='coerce').astype('Int32'),
    'bool': lambda x: x.astype(bool),
}

# Tushare dataframe 各个接口返回的列名映射
TUSHARE_COLUMN_MAPPINGS: dict[str, str] = {
    'ts_code': 'symbol',
    'trade_date': 'date',
    'open': 'open',
    'high': 'high',
    'low': 'low',
    'close': 'close',
    'pre_close': 'pre_close',
    'change': 'change',
    'pct_chg': 'pct_chg',
    'vol': 'vol',
    'amount': 'amount',
    'stk_code': 'stock_code',
    'stk_short_name': 'stock_name',
    'bond_short_name': 'cb_name',
}


class FileManager:
    """
    负责 Parquet 文件的读写、数据类型验证和转换。
    """
    def __init__(self, base_data_path: Union[str, Path, None] = None):
        """
        初始化 FileManager。
        
        Args:
            base_data_path (Union[str, Path]): 数据的根存储路径。
        """
        self.logger = get_logger(__name__)

        if base_data_path and Path(base_data_path).exists():
            self.base_data_path = Path(base_data_path)
            self.logger.info(f"使用自定义数据路径: {self.base_data_path}")
        else:
            self.base_data_path = Path(__file__).parent.parent / 'data'
            self.logger.warning(f"外部路径不存在或未设置，数据将保存到默认路径：{self.base_data_path}")


    def _load_schema_config(self, schema_name: str) -> list[dict[str, str]]:
        """
        加载指定数据类型的 YAML 规范文件。
        """
        schema_path = Path(__file__).parent.parent / 'schema' / f'{schema_name}.yaml'
        if not schema_path.exists():
            raise FileNotFoundError(f"Schema file not found at: {schema_path}")
            
        with open(schema_path, 'r', encoding='utf-8') as file:
            schema_config: dict[str, Any] = yaml.safe_load(file)
            if not isinstance(schema_config, dict) or 'fields' not in schema_config:
                raise ValueError(f"Invalid schema format in {schema_path}: 'fields' key missing")
            for col in schema_config['fields']:
                if not all(k in col for k in ['name', 'type']):
                    raise ValueError(f"Invalid column definition in {schema_path}: missing 'name' or 'type'")
            return schema_config['fields']

    def get_pyarrow_schema(self, schema_name: str) -> pa.Schema:
        """
        根据 YAML 规范文件创建 PyArrow Schema。
        
        Args:
            schema_name (str): 规范文件的名称（不含扩展名）。
        """
        schema_config = self._load_schema_config(schema_name)
        fields = []
        for col in schema_config:
            name = col['name']
            pandas_type_str = col['type']
            
            if pandas_type_str not in PANDAS_TO_PYARROW_TYPES:
                raise ValueError(f"不支持的数据类型: {pandas_type_str}")
            
            pa_type = PANDAS_TO_PYARROW_TYPES[pandas_type_str]
            fields.append(pa.field(name, pa_type))
            
        return pa.schema(fields)

    def convert_dataframe_types(self, df: pd.DataFrame, schema_name: str) -> pd.DataFrame:
        """
        根据 YAML 配置将 DataFrame 的列类型转换为指定的 Pandas 类型。
        
        Args:
            df (pd.DataFrame): 输入的 DataFrame。
            schema_name (str): 用于类型转换的规范文件名称。
        
        Returns:
            pd.DataFrame: 转换后的 DataFrame，列类型符合 YAML 定义。
        """
        if df.empty:
            self.logger.warning(f"DataFrame 为空，跳过类型转换")
            return df
        
        schema_config = self._load_schema_config(schema_name)
        converted_df = df.copy()  # 创建副本以避免修改原始数据
        # 先重命名列以匹配规范
        converted_df.rename(columns=TUSHARE_COLUMN_MAPPINGS, inplace=True)
        
        for col in schema_config:
            col_name = col['name']
            pandas_type = col['type']
            
            if col_name not in converted_df.columns:
                self.logger.warning(f"列 {col_name} 在 DataFrame 中不存在，跳过类型转换")
                continue
                
            try:
                converter = PANDAS_TYPE_CONVERTERS[pandas_type]
                converted_df[col_name] = converter(converted_df[col_name])
                if converted_df[col_name].isna().any():
                    self.logger.warning(f"列 {col_name} 在转换为 {pandas_type} 时产生缺失值")
            except Exception as e:
                self.logger.error(f"列 {col_name} 转换为 {pandas_type} 失败: {e}")
                continue

        converted_df.sort_values(by='date', inplace=True, ignore_index=True) if 'date' in converted_df.columns else None
        
        return converted_df

    def validate_and_save(self, df: pd.DataFrame, file_path: Path, schema_name: str) -> None:
        """
        验证 DataFrame 的数据类型并将其保存为 Parquet 文件。
        
        Args:
            df (pd.DataFrame): 需要保存的 DataFrame。
            file_path (Path): 文件保存路径。
            schema_name (str): 用于验证的规范文件名称。
        """
        if df.empty:
            self.logger.warning(f"DataFrame 为空，跳过保存: {file_path.name}")
            return
        
        try:
            # 1. 转换 DataFrame 的列类型
            converted_df = self.convert_dataframe_types(df, schema_name)
            
            # 2. 获取 PyArrow Schema
            pa_schema = self.get_pyarrow_schema(schema_name)

            # 3. 验证列名是否匹配
            expected_columns = {field.name for field in pa_schema}
            actual_columns = set(converted_df.columns)
            if expected_columns != actual_columns:
                missing_cols = expected_columns - actual_columns
                extra_cols = actual_columns - expected_columns
                error_msg = []
                if missing_cols:
                    self.logger.warning(f"缺少列: {missing_cols},空值填充")
                    converted_df[list(missing_cols)] = pd.NA
                    # error_msg.append(f"")
                if extra_cols:
                    error_msg.append(f"多余列: {extra_cols}")
                    raise ValueError(f"DataFrame 列名与 Schema 不匹配: {'; '.join(error_msg)}")
                      
            # 4. 检查目标路径是否已经存在，如果存在则读取现有数据合并
            if file_path.exists():
                self.logger.info(f"文件已存在，正在加载现有数据以进行合并: {file_path}")
                existing_df = self.load_data(file_path, schema_name)
                if not existing_df.empty:
                    converted_df = pd.concat([existing_df, converted_df], ignore_index=True) \
                        .drop_duplicates(subset=['symbol', 'date'], keep='last') \
                        .sort_values(by='date').reset_index(drop=True)
                    self.logger.info(f"合并后的数据行数: {converted_df.shape[0]}")

            # 5. 如果self.base_data_path不是Path(__file__).parent.parent / 'data',
            #    则判断目录下是否存在，如果存在则合并数据，并删除旧文件
            if self.base_data_path != Path(__file__).parent.parent / 'data':
                custom_file_path = self.base_data_path / 'data' / schema_name / file_path.name
                if custom_file_path.exists():
                    self.logger.info(f"自定义路径下文件已存在，正在加载现有数据以进行合并: {custom_file_path}")
                    existing_df = self.load_data(custom_file_path, schema_name)
                    if not existing_df.empty:
                        converted_df = pd.concat([existing_df, converted_df], ignore_index=True) \
                            .drop_duplicates(subset=['symbol', 'date'], keep='last') \
                            .sort_values(by='date').reset_index(drop=True)
                        self.logger.info(f"合并后的数据行数: {converted_df.shape[0]}")

            # 6. 将 DataFrame 转换为 PyArrow Table 并验证
            table = pa.Table.from_pandas(converted_df, schema=pa_schema, preserve_index=False)
            
            # 7. 确保目录存在
            file_path.parent.mkdir(parents=True, exist_ok=True)

            # 8. 写入 Parquet 文件
            pq.write_table(table, file_path, compression='snappy')
            self.logger.info(f"数据成功保存到 {file_path}")
            
        except Exception as e:
            self.logger.error(f"数据验证或保存失败: {e}")
            raise

    def load_data(self, file_path: Path, schema_name: str, adj: str='None', start_date: Optional[str]=None, end_date: Optional[str]=None) -> pd.DataFrame:
        """
        从 Parquet 文件中加载数据，并根据 Schema 再次验证。
        
        Args:
            file_path (Path): Parquet 文件路径。
            schema_name (str): 对应的规范文件名称。
            
        Returns:
            pd.DataFrame: 加载后的 DataFrame。
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found at: {file_path}")

        try:
            # 直接使用 PyArrow 加载并验证 Schema
            pa_schema = self.get_pyarrow_schema(schema_name)
            table = pq.read_table(file_path, schema=pa_schema)
            df = table.to_pandas()
            
            if start_date or end_date:
                start_ts = pd.to_datetime(start_date) if start_date else df['date'].min()
                end_ts = pd.to_datetime(end_date) if end_date else df['date'].max()
                df = df.loc[(df['date']>=start_ts) & (df['date']<=end_ts)]
                self.logger.info(f"数据已按日期范围筛选: {start_ts.strftime('%Y-%m-%d')} - {end_ts.strftime('%Y-%m-%d')}")
            
            # 判断是否复权
            if adj=='hfq':
                # 后复权
                for col in ['open', 'high', 'low', 'close']:
                    df[col] = df[col] * df['adj_factor']
            elif adj=='qfq':
                today_adj = df.loc[df['date'].max(),'adj_factor']
                
                for col in ['open', 'high', 'low', 'close']:
                    df[col] = df[col] * df['adf_factor'] / today_adj
                         
            self.logger.info(f"数据成功从 {file_path} 加载并验证。")
            return df
        
        except Exception as e:
            self.logger.error(f"从 {file_path} 加载数据时发生错误: {e}")
            raise

if __name__ == "__main__":
    from finetic.data_pipeline.config import BASE_OUTPUT_DIR
    # 简单测试
    fm = FileManager(base_data_path=BASE_OUTPUT_DIR)
    schema = 'stock_daily'
    file_path = fm.base_data_path / 'data' / schema / '000001.SZ.parquet'
    # 假设文件已经存在
    loaded_df = fm.load_data(file_path, schema)
    print(loaded_df.tail())