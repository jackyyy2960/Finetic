import pandas as pd
from finetic.data_pipeline.loader.file_manager import FileManager
from finetic.common.backtest_engine import BacktestEngine
from finetic.strategies.sample_strategy.strategy import SMACross  # 导入同目录下的策略

# 从 config.py 中加载配置
from finetic.data_pipeline.config import BASE_OUTPUT_DIR
from finetic.strategies.sample_strategy.config import STRATEGY_PARAMS, BACKTEST_PARAMS, DATA_PARAMS

def run_strategy_backtest():
    """
    运行策略回测的主函数。
    """
    print("--- 启动策略回测 ---")

    try:
        # 1. 初始化文件管理器和数据加载
        file_manager = FileManager(BASE_OUTPUT_DIR)
        file_path = file_manager.base_data_path / 'data' / DATA_PARAMS['schema_name'] / f"{DATA_PARAMS['symbol']}.parquet"

        if not file_path.exists():
            print(f"错误: 未找到数据文件 {file_path}")
            print("请先运行数据收集脚本来获取数据。")
            return

        print(f"正在加载数据: {file_path}")
        df: pd.DataFrame = file_manager.load_data(file_path, DATA_PARAMS['schema_name'])
        
        # 筛选回测日期范围内的数据
        df = df[(df['date'] >= DATA_PARAMS['start_date']) & (df['date'] <= DATA_PARAMS['end_date'])]
        if df.empty:
            print("错误: 指定日期范围内无数据。")
            return
        
        # 将日期列设为索引
        df.set_index('date', inplace=True)
        
        # 2. 实例化和配置回测引擎
        engine = BacktestEngine(
            initial_cash=BACKTEST_PARAMS['initial_cash'],
            commission=BACKTEST_PARAMS['commission']
        )
        engine.add_data(df, name=DATA_PARAMS['symbol'])
        engine.add_strategy(SMACross, **STRATEGY_PARAMS)
        engine.use_coc()  # 启用 COC 计算（如果需要）
    
        # 3. 运行回测并获取结果
        final_value = engine.run()
        print("\n--- 回测完成 ---")
        print("最终结果:")
        print(final_value)

    except Exception as e:
        print(f"回测过程中发生错误: {e}")

if __name__ == '__main__':
    run_strategy_backtest()