import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from scipy import stats


plt.rcParams['font.sans-serif'] = ['PingFang HK']
plt.rcParams['axes.unicode_minus'] = False



class ICAnalyzer:

    """
    IC 分析
    """
    def __init__(self, factors: dict[str, pd.DataFrame], prices: pd.DataFrame):
        self.factors = factors
        self.prices = prices
        self.ic_results = {}
    
    def calculate_forward_returns(self, periods=[1, 5, 10, 20]):
        forward_returns = {}
        for period in periods:
            forward_returns[f"ret_{period}"] = self.prices.pct_change(period).shift(-period)
        return forward_returns
    
    def calculate_ic(self,
                     factor_values: pd.DataFrame, 
                     forward_rets: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
        """
        计算IC序列
        """
        ic_series = {}

        for ret_name, forward_ret in forward_rets.items():
            # 对齐日期
            common_index = factor_values.index.intersection(forward_ret.index)
            factor_aligned = factor_values.loc[common_index]
            ret_aligned = forward_ret.loc[common_index]

            # 计算截面IC
            ic_daily = []
            dates = []

            for date in common_index:
                factor_t = factor_aligned.loc[date]
                ret_t = ret_aligned.loc[date]
                valid_idx = factor_t.notna() & ret_t.notna()
                if valid_idx.sum() > 5:
                    # 秩相关
                    ic = factor_t.loc[valid_idx].corr(ret_t.loc[valid_idx], method='spearman')
                    ic_daily.append(ic)
                    dates.append(date)
            
            ic_series[ret_name] = pd.Series(ic_daily, index=dates)
        
        return ic_series
        
    def analyze_factor(self, factor_name, factor_values):
        forward_rets = self.calculate_forward_returns()
        ic_series = self.calculate_ic(factor_values, forward_rets)
        ic_stats = {}
        for period, ic_vals in ic_series.items():
            if len(ic_vals) > 0:
                ic_stats[period] = {
                    "IC Mean": ic_vals.mean(),
                    "IC std": ic_vals.std(),
                    "IC IR": ic_vals.mean() / ic_vals.std() if ic_vals.std() > 0 else 0
                }
        self.ic_results[factor_name] = {
            "ic_series": ic_series,
            "ic_stats": pd.DataFrame(ic_stats).T
        }

        return ic_series, ic_stats
    
    def plot_ic_analysis(self, factor_name):
        if factor_name not in self.ic_results:
            print(f"未找到因子{factor_name}的分析结果")
            return
        ic_series = self.ic_results[factor_name]['ic_series']
        ic_stats = self.ic_results[factor_name]['ic_stats']

        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        fig.suptitle(f'{factor_name} - IC分析', fontsize=16)

        # IC time series
        ax = axes[0, 0]
        for period, ic_vals in ic_series.items():
            ic_vals.rolling(window=20).mean().plot(ax=ax, label=f"{period}")
        ax.axhline(y=0, color='r', linestyle='--', alpha=0.5)
        ax.set_title("IC 时间序列（20ma）")
        ax.set_xlabel("Date")
        ax.set_ylabel("IC")
        ax.legend()
        ax.grid(True, alpha=0.3)

        # IC distribution
        ax = axes[0, 1]
        all_ic = []
        labels = []
        for period, ic_vals in ic_series.items():
            if len(ic_vals) > 0:
                all_ic.append(ic_vals.values)
                labels.append(period)
        
        if all_ic:
            ax.boxplot(all_ic, labels=labels)
            ax.axhline(y=0, color='r', linestyle='--', alpha=0.5)
            ax.set_title('IC值分布')
            ax.set_xlabel('持有期')
            ax.set_ylabel('IC值')
            ax.grid(True, alpha=0.3)
        
        # 3. IC衰减
        ax = axes[1, 0]
        periods = []
        ic_means = []
        for period, stats in ic_stats.iterrows():
            periods.append(int(period.split('_')[1].replace('d', '')))
            ic_means.append(stats['IC Mean'])
        
        if periods:
            ax.plot(periods, ic_means, marker='o', linewidth=2)
            ax.axhline(y=0, color='r', linestyle='--', alpha=0.5)
            ax.set_title('IC衰减曲线')
            ax.set_xlabel('持有期（天）')
            ax.set_ylabel('平均IC')
            ax.grid(True, alpha=0.3)
        
        # 4. IC统计表
        ax = axes[1, 1]
        ax.axis('off')
        if not ic_stats.empty:
            table_data = ic_stats.round(4)
            table = ax.table(cellText=table_data.values,
                           rowLabels=table_data.index,
                           colLabels=table_data.columns,
                           cellLoc='center',
                           loc='center')
            table.auto_set_font_size(False)
            table.set_fontsize(9)
            table.scale(1.2, 1.5)
            ax.set_title('IC统计量')
        
        plt.tight_layout()
        plt.show()
        
        # 打印统计摘要
        print(f"\n{factor_name} IC统计摘要:")
        print(ic_stats.round(4))

def create_sample_data(n_stocks=50, n_days=1200):
    """创建模拟的沪深300成分股数据"""
    dates = pd.date_range('2019-01-01', periods=n_days, freq='D')
    stocks = [f'Stock_{i:03d}' for i in range(1, n_stocks+1)]
    
    # 创建多层列索引
    metrics = ['open', 'close', 'volume', 'turnover']
    columns = pd.MultiIndex.from_product([stocks, metrics], names=['stock', 'metric'])
    
    # 生成随机数据
    np.random.seed(42)
    
    # 基础价格
    base_prices = np.random.uniform(10, 100, n_stocks)
    
    data = {}
    for i, stock in enumerate(stocks):
        # 生成价格序列（随机游走）
        returns = np.random.normal(0.0005, 0.02, n_days)
        price_series = base_prices[i] * np.exp(np.cumsum(returns))
        
        # 添加一些基本模式
        trend = np.linspace(0, 0.2, n_days)  # 长期趋势
        seasonal = 0.1 * np.sin(np.linspace(0, 4*np.pi, n_days))  # 季节性
        
        close_prices = price_series * (1 + trend + seasonal)
        open_prices = close_prices * np.random.normal(1, 0.01, n_days)
        
        # 成交量
        volumes = np.random.lognormal(15, 1, n_days) * (1 + 0.5*np.sin(np.linspace(0, 8*np.pi, n_days)))
        
        # 换手率
        turnovers = np.random.uniform(0.1, 5, n_days)
        
        data[(stock, 'open')] = open_prices
        data[(stock, 'close')] = close_prices
        data[(stock, 'volume')] = volumes
        data[(stock, 'turnover')] = turnovers
    
    df = pd.DataFrame(data, index=dates)
    return df

class FactorConstructor:
    """因子构建器"""
    
    @staticmethod
    def calculate_roe_factor(data, window=252):
        """
        基本面因子：净资产收益率因子（模拟）
        使用价格和成交量信息模拟ROE
        """
        # 获取收盘价
        close_data = data.xs('close', axis=1, level=1)
        
        # 模拟ROE：使用过去一年的收益率与波动率比值作为代理变量
        returns = close_data.pct_change()
        
        # 年化收益率
        annual_return = returns.rolling(window=window, min_periods=int(window*0.8)).mean() * 252
        
        # 年化波动率
        annual_vol = returns.rolling(window=window, min_periods=int(window*0.8)).std() * np.sqrt(252)
        
        # 模拟ROE（夏普比率的变体）
        roe_factor = annual_return / (annual_vol + 1e-8)
        
        # 添加一些基本面特征：高成交量 + 稳定增长的公司ROE更高
        volume_data = data.xs('volume', axis=1, level=1)
        volume_rank = volume_data.rolling(window=60).mean().rank(axis=1, pct=True)
        roe_factor = roe_factor * (0.7 + 0.3 * volume_rank)
        
        return roe_factor
    
    @staticmethod
    def calculate_momentum_factor(data, short_window=20, long_window=60):
        """
        量价因子：动量因子
        短期动量与长期动量的结合
        """
        close_data = data.xs('close', axis=1, level=1)
        
        # 计算收益率
        returns = close_data.pct_change()
        
        # 短期动量
        short_momentum = close_data.pct_change(periods=short_window)
        
        # 长期动量
        long_momentum = close_data.pct_change(periods=long_window)
        
        # 动量因子：短期动量调整后的长期动量
        momentum_factor = long_momentum * (1 + short_momentum)
        
        # 加入成交量确认
        volume_data = data.xs('volume', axis=1, level=1)
        volume_change = volume_data.pct_change(periods=5)
        volume_confirmation = np.sign(volume_change) * np.minimum(np.abs(volume_change), 1)
        
        momentum_factor = momentum_factor * (1 + 0.2 * volume_confirmation)
        
        return momentum_factor
    
    @staticmethod
    def calculate_volume_weighted_rsi(data, window=14):
        """
        另一个量价因子示例：成交量加权的RSI
        """
        close_data = data.xs('close', axis=1, level=1)
        volume_data = data.xs('volume', axis=1, level=1)
        
        # 计算价格变化
        delta = close_data.diff()
        
        # 计算收益和损失
        gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
        
        # 计算RSI
        rs = gain / (loss + 1e-8)
        rsi = 100 - (100 / (1 + rs))
        
        # 成交量加权
        volume_weight = volume_data.rolling(window=window).mean()
        volume_weight_normalized = volume_weight.div(volume_weight.sum(axis=1), axis=0)
        
        # 成交量加权RSI
        volume_weighted_rsi = rsi * (1 + volume_weight_normalized)
        
        return volume_weighted_rsi

if __name__ == "__main__":
    data = create_sample_data()
    factor_constructor = FactorConstructor()
    roe_factor = factor_constructor.calculate_roe_factor(data)

    # 量价因子：动量因子
    momentum_factor = factor_constructor.calculate_momentum_factor(data)
    ic_analyzer = ICAnalyzer(
        factors={'ROE': roe_factor, 'Momentum': momentum_factor},
        prices=data.xs('close', axis=1, level=1)
    )
    momentum_ic_series, momentum_ic_stats = ic_analyzer.analyze_factor('Momentum', momentum_factor)
    momentum_ic_series, momentum_ic_stats = ic_analyzer.analyze_factor('Momentum', momentum_factor)
    ic_analyzer.plot_ic_analysis('Momentum')