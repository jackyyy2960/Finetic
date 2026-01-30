import pandas as pd
from typing import Dict, Any

import backtrader as bt

def get_basic_metrics(results: Any) -> Dict[str, float]:
    """
    从 backtrader 的结果中提取并计算基本的性能指标。
    
    Args:
        results: backtrader 引擎运行后的结果。
        
    Returns:
        Dict[str, float]: 包含关键指标的字典。
    """
    final_result = {}
    
    # 假设我们在 backtest_engine 中添加了 MaxDrawDown 和 Sharperatio 分析器
    result_list = results[0] # backtrader results是一个列表
    
    # --- 1. 提取 MaxDrawDown ---
    # dd_analyzer = result_list.analyzers.get(bt.analyzers.DrawDown)
    dd_analyzer = result_list.analyzers.DrawDown
    if dd_analyzer:
        final_result['Max_Drawdown_Percent(%)'] = dd_analyzer.get_analysis()['max']['drawdown']
    
    # --- 2. 提取 Sharpe Ratio ---
    # sharpe_analyzer = result_list.analyzers.get(bt.analyzers.SharpeRatio)
    sharpe_analyzer = result_list.analyzers.SharpeRatio
    if sharpe_analyzer:
        final_result['Sharpe_Ratio_Annualized(%)'] = sharpe_analyzer.get_analysis()['sharperatio']
        
    # --- 3. 提取交易次数 ---
    # 假设我们添加了 TradeAnalyzer
    trade_analyzer = result_list.analyzers.TradeAnalyzer
    if trade_analyzer:
        final_result['Total_Trades'] = trade_analyzer.get_analysis().total.closed
    
    # --- 4. 计算总收益率 ---
    initial_value = results[0].broker.startingcash
    final_value = results[0].broker.getvalue()
    Holding_period_return = (final_value - initial_value) / initial_value * 100
    final_result['Holding_period_return(%)'] = Holding_period_return

    return final_result