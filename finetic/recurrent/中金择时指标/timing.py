import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates # 导入日期处理模块

from typing import Optional
from sklearn.linear_model import LinearRegression


from finetic.data_pipeline.loader.data_loader import DataLoader
from finetic.data_pipeline.config import BASE_OUTPUT_DIR
from finetic.data_pipeline.env import TUSHARE_TOKEN

plt.rcParams['font.sans-serif']=['Songti SC'] # 使用中文字体
plt.rcParams['axes.unicode_minus']=False


class ZJTiming:
    def __init__(self, start_date, end_date):
        self.data_loader = DataLoader(BASE_OUTPUT_DIR)
        self.start_date = start_date
        self.end_date = end_date
        self.cb_value: Optional[pd.DataFrame] = None
        self.cb_over_rate: Optional[pd.DataFrame] = None
        self.bond_over_rate: Optional[pd.DataFrame] = None

    def _regressionCBVal(self, date, codes):
        if len(codes) < 6:
            raise ValueError("样本数量太少")
        
        dfL = pd.DataFrame({
            "x": self.cb_value.loc[date, codes]/100. ,
            "ConvPrem": self.cb_over_rate.loc[date, codes]
        })
        dfL.dropna(inplace=True)
        dfL['1_x'] = 1. / dfL['x']
        lr = LinearRegression()
        lr.fit(dfL.loc[:, ['1_x', 'x']], dfL.loc[:, 'ConvPrem'])
        return [lr.intercept_] + list(lr.coef_), sum(lr.coef_)+lr.intercept_, lr.score(dfL.loc[:, ['1_x', 'x']], dfL.loc[:, 'ConvPrem'])

    def Premium_100_ratio(self, plot=True):
        if not self.cb_value: # type: ignore
            self.cb_value = self.data_loader.load_field_as_wide('cb_daily', 'cb_value', self.start_date, self.end_date)
            self.cb_value.index = pd.to_datetime(self.cb_value.index, format='%Y%m%d')

        if not self.cb_over_rate: # type: ignore
            self.cb_over_rate = self.data_loader.load_field_as_wide('cb_daily', 'cb_over_rate', self.start_date, self.end_date)
            self.cb_over_rate.index = pd.to_datetime(self.cb_over_rate.index, format='%Y%m%d')

        result_df = pd.DataFrame(index=self.cb_value.index, columns=['百元溢价率'])
        for index, row in self.cb_value.iterrows():
            date = index
            codes = row.dropna().index.tolist()
            if len(codes) >= 6:
                coef_list, overrate, score = self._regressionCBVal(date, codes)
                result_df.at[date, '百元溢价率'] = overrate # type: ignore
            else:
                continue

        if plot:
            plt.figure(figsize=(16, 9))
            plt.plot(result_df['百元溢价率'], label='百元溢价率')
            ax = plt.gca() # 获取当前坐标轴
            # 设置 X 轴主刻度为年份
            ax.xaxis.set_major_locator(mdates.YearLocator())
            # 设置显示格式为 "YYYY"
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
            # 在标题中写入最新数值
            latest_date = result_df.index[-1].strftime('%Y-%m-%d')
            latest_value = result_df['百元溢价率'].iloc[-1]
            plt.title(f'百元溢价率\n最新日期: {latest_date}, 最新值: {latest_value:.2f}')
            plt.grid()
            plt.show()
        
        return result_df
    
    def CBValue_premium(self, plot=True):
        if not self.cb_value: # type: ignore
            self.cb_value = self.data_loader.load_field_as_wide('cb_daily', 'cb_value', self.start_date, self.end_date)
            self.cb_value.index = pd.to_datetime(self.cb_value.index, format='%Y%m%d')

        if not self.bond_over_rate: # type: ignore
            self.bond_over_rate = self.data_loader.load_field_as_wide('cb_daily', 'bond_over_rate', self.start_date, self.end_date)
            self.bond_over_rate.index = pd.to_datetime(self.bond_over_rate.index, format='%Y%m%d')

        # 选择cb_value小于70的转债
        # mask = (self.cb_value < 70) 
        result_df = pd.DataFrame(index=self.cb_value.index, columns=['cb_value_premium'])
        result_df['cb_value_premium'] = self.bond_over_rate[self.cb_value < 70].mean(axis=1, skipna=True)
        result_df['premium_bias'] = result_df['cb_value_premium'] - result_df['cb_value_premium'].rolling(window=21).mean()

        if plot:
            plt.figure(figsize=(16, 9))
            plt.plot(result_df['premium_bias'], label='债性转债21日偏离')
            ax = plt.gca() # 获取当前坐标轴
            # 设置 X 轴主刻度为年份
            ax.xaxis.set_major_locator(mdates.YearLocator())
            # 设置显示格式为 "YYYY"
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
            # 在标题中写入最新数值
            latest_date = result_df.index[-1].strftime('%Y-%m-%d')
            latest_value = result_df['premium_bias'].iloc[-1]
            plt.title(f'债性转债21日偏离\n最新日期: {latest_date}, 最新值: {latest_value:.2f}')
            plt.grid()
            plt.show()

        return result_df
    
    def _calculate_40d_return_diff(self, df1: pd.DataFrame, df2: pd.DataFrame) -> pd.DataFrame:
        df1['trade_date'] = pd.to_datetime(df1['trade_date'], format='%Y%m%d')
        df2['trade_date'] = pd.to_datetime(df2['trade_date'], format='%Y%m%d')
        df1.set_index('trade_date', inplace=True)
        df2.set_index('trade_date', inplace=True)
        df1.sort_index(inplace=True)
        df2.sort_index(inplace=True)
        ret1 = df1['close'].pct_change(periods=40)  # 40日涨跌幅
        ret2 = df2['close'].pct_change(periods=40)

        ret_diff = (ret1 - ret2).dropna().to_frame(name='ret_diff')
        return ret_diff


    def Style_switch(self, plot=True):
        import tushare as ts
        ts.set_token(TUSHARE_TOKEN)
        ts_pro = ts.pro_api()
        now = pd.Timestamp.now().strftime('%Y%m%d')
        # 获取从2015年以来的四个指数数据
        sz50_df = ts_pro.index_daily(ts_code='000016.SH', start_date=self.start_date, end_date=now)
        sz1000_df = ts_pro.index_daily(ts_code='000852.SH', start_date=self.start_date, end_date=now)
        growth_df = ts_pro.index_daily(ts_code='399370.SZ', start_date=self.start_date, end_date=now)
        value_df = ts_pro.index_daily(ts_code='399371.SZ', start_date=self.start_date, end_date=now)
        BMS = self._calculate_40d_return_diff(sz50_df, sz1000_df)
        VMG = self._calculate_40d_return_diff(value_df, growth_df)
        

        if plot:
            plt.figure(figsize=(12, 6))
            plt.plot(BMS.index, BMS['ret_diff']*100, label='大盘赢小盘')
            plt.plot(VMG.index, VMG['ret_diff']*100, label='价值赢成长')
            plt.legend()    
            latest_date = BMS.index[-1].strftime('%Y-%m-%d')
            latest_value_BMS = BMS['ret_diff'].iloc[-1]
            latest_value_VMG = VMG['ret_diff'].iloc[-1]
            BMS_winner = '大盘' if latest_value_BMS > 0 else '小盘'
            VMG_winner = '价值' if latest_value_VMG > 0 else '成长'
            plt.title(f'40日涨跌幅差走势图, 最新一期:{latest_date}, \n' + \
                        f'大盘赢小盘: {latest_value_BMS:.2%}, 价值赢成长: {latest_value_VMG:.2%}\n' + \
                        f"目前风格是: {BMS_winner}_{VMG_winner}", loc='center', multialignment='center')
            plt.xlabel('日期')
            plt.ylabel('涨跌幅差')
            plt.grid()
            plt.show()
        

if __name__ == "__main__":
    zjTiming = ZJTiming(start_date='20230101', end_date='20260129')
    # result_df = zjTiming.Premium_100_ratio()
    # zjTiming.Style_switch()
    result_df = zjTiming.CBValue_premium()