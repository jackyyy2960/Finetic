import torch
from torch.distributions import Normal

class MonteCarloOptionPricing:
    def __init__(self, r, S0, K, T, mue, sigma, 
                 div_yield=0.0, order=25,
                 simulation_rounds=10000,
                 fix_random_seed=False, use_gpu=True, **kwargs) -> None:
        torch._assert(sigma>=0, 'Volatility should larger than 0')
        torch._assert(S0>=0, 'Stock price should larger than 0')
        torch._assert(T>=0, 'Time should larger than 0')
        torch._assert(div_yield>=0, 'Dividend yield should larger than 0')

        if use_gpu:
            if torch.backends.cuda.is_built():
                self.device = torch.device('cuda')
            elif torch.backends.mps.is_built():
                self.device = torch.device('mps')
            else:
                self.device = torch.device('cpu')
        
        self.S0 = S0
        self.K = K if isinstance(K, torch.Tensor) else torch.tensor(K, dtype=torch.float, device=self.device)
        self.T = T
        self.mue = torch.tensor(mue, dtype=torch.float, requires_grad=True, device=self.device)
        self.div_yield = div_yield if isinstance(div_yield, torch.Tensor) else torch.tensor(div_yield,
                                                                                            dtype=torch.float,
                                                                                            device=self.device)
        self.no_of_slice = int(T * 252) # 模拟股价走势的天数
        self.simulation_rounds = int(simulation_rounds)
        self.rfr =  r   # 到期收益率
        self.r = torch.full((self.simulation_rounds, self.no_of_slice), r/252, dtype=torch.float).to(self.device)
        ones_matrix = torch.ones((self.simulation_rounds, self.no_of_slice), dtype=torch.float).to(self.device)
        self.sigma = sigma if isinstance(sigma, torch.Tensor) else torch.tensor(sigma, dtype=torch.float, device=self.device)
        self.sigma = ones_matrix * self.sigma

        self.h = self.T / self.no_of_slice  # 1/252 收益率，波动率都是年化的，每个step就是1/252
        self.terminal_prices = []
        self.order = order
        self.deltaT = self.T / 10
        
        if fix_random_seed:
            torch.manual_seed(2026)
    
    def stock_price_simulation(self, coupon, payment_year, payment_maturity, 
                               payment_per_year, **kwargs):
        """
        coupon: 利息序列
        payment_year: 现阶段是转债票息的第几年
        payment_maturity: 下次派息的时间
        payment_per_year: 过多少天派一次息
        """
        self.exp_rf = (self.rfr - self.div_yield - 0.5*(self.sigma**2)) * self.h    # 到期收益率测度
        self.exp_mu = (self.mue - self.div_yield - 0.5*(self.sigma**2)) * self.h    # 真实测度收益率
        sig = self.sigma.clone()
        h_t = torch.tensor(self.h).clone()
        self.exp_diffusion = sig * torch.sqrt(h_t).to(self.device) # sigma * \sqrt(t)
        
        # Random number generation and price array initialization
        self.z_t = torch.randn((self.simulation_rounds, self.no_of_slice)).to(self.device)  # 服从N(0,1)的正态分布
        self.price_array = torch.zeros((self.simulation_rounds, self.no_of_slice)).to(self.device)  # 存储股价序列
        self.price_array[:, 0] = self.S0    # 第一日的股价为S0
        diffusion_term = self.z_t * self.exp_diffusion  # \sigma * dW_t

        growth_term = self.exp_mu + diffusion_term  # 真实测度下的股价X
        self.price_array[:, 1:] = self.S0 * torch.cumprod(torch.exp(growth_term[:, :-1]), dim=1)    # 横向计算股价序列S_t=S0*exp(growth_term)

        # 计算似然比例q(x)/p(x) fx / gx
        rf_t = (self.rfr - (sig**2) / 2) * h_t
        mu_t = (self.mue - (sig**2) / 2) * h_t
        sigma_t = sig * torch.sqrt(h_t)
        f = Normal(rf_t.clone(), sigma_t)   # 到期收益率测度
        g = Normal(mu_t.clone(), sigma_t)   # 真实测度
        X = mu_t + sigma_t * self.z_t
        # 计算同一个样本 X 在 f 分布下的概率密度与在 g 分布下的概率密度的比值。
        self.likelihood_ratio = torch.exp(f.log_prob(X) - g.log_prob(X))
        self.likelihood_ratio[:, 1:] = torch.cumprod(self.likelihood_ratio[:, :-1], dim=1)  # 似然比乘积

        # 处理coupon的输入
        coupon_list = coupon.split(',')
        cleaned_coupon = [float(c.strip()) for c in coupon_list]
        cleaned_coupon[-1] = cleaned_coupon[-1] - 100   # 最后一次的票息带上了面值
        self.cleaned_coupon = cleaned_coupon

        indices = torch.arange(payment_maturity-1, self.no_of_slice, payment_per_year)
        self.coupon_array = torch.zeros((self.simulation_rounds, self.no_of_slice)).to(self.device)
        self.coupon_array[:, indices] = torch.tensor(cleaned_coupon[payment_year-1:],dtype=torch.float).to(self.device).unsqueeze(0)

        # Compute terminal price & Statistics
        self.terminal_prices = self.price_array[:, -1].clone()
        self.stock_price_expectation = torch.mean(self.terminal_prices).to(self.device)
        self.stock_price_standard_error = torch.std(self.terminal_prices).to(self.device) / torch.sqrt(
            torch.tensor(len(self.terminal_prices), dtype=torch.float).to(self.device)
        )

        return self.stock_price_expectation, self.stock_price_standard_error
    
    def redeem_conditions(self, pricelist, redeem_price, short_days, startpoint, redeemlimit, redeemstatus):
        pricelist_tensor = torch.tensor(pricelist).clone().detach().requires_grad_(True).to(self.device)
        redeem_price_tensor = torch.tensor(redeem_price).clone().detach().requires_grad_(True).to(self.device)
        short_days_tensor = torch.tensor(short_days).clone().detach().to(self.device)
        startpoint_tensor = torch.tensor(startpoint).clone().detach().requires_grad_(True).to(self.device)
        redeemlimit_tensor = torch.tensor(redeemlimit).clone().detach().requires_grad_(True).to(self.device)
        redeemstatus_tensor = torch.tensor(redeemstatus).clone().detach().requires_grad_(True).to(self.device)

        condition1 = torch.sum(pricelist_tensor.t().ge(redeem_price_tensor), dim=0).ge(short_days_tensor).long().to(self.device)
        condition2 = redeemlimit_tensor.ne(1).long().to(self.device)
        condition3 = startpoint_tensor.le(0).long().to(self.device)
        condition4 = redeemstatus_tensor.eq(0).long().to(self.device)

        return torch.sum(torch.stack([condition1, condition2, condition3, condition4]), dim=0) == 4
    
    def revise_conditions(self, pricelist, revise_price, short_days, startpoint, reviselimit, redeemstatus):
        pricelist_tensor = torch.tensor(pricelist).clone().detach().requires_grad_(True).to(self.device)
        revise_price_tensor = torch.tensor(revise_price).clone().detach().requires_grad_(True).to(self.device)
        short_days_tensor = torch.tensor(short_days).clone().detach().to(self.device)
        startpoint_tensor = torch.tensor(startpoint).clone().detach().requires_grad_(True).to(self.device)
        reviselimit_tensor = torch.tensor(reviselimit).clone().detach().requires_grad_(True).to(self.device)
        redeemstatus_tensor = torch.tensor(redeemstatus).clone().detach().requires_grad_(True).to(self.device)

        condition1 = torch.sum(pricelist_tensor.t().le(revise_price_tensor), dim=0).gt(short_days_tensor).long().to(self.device)
        condition2 = reviselimit_tensor.ne(-1).long().to(self.device)
        condition3 = startpoint_tensor.ge(0).long().to(self.device)
        condition4 = redeemstatus_tensor.eq(0).long().to(self.device)

        return torch.sum(torch.stack([condition1, condition2, condition3, condition4]), dim=0) == 4
    
    def initialized_cbinfo(self, rdld=30, rdsd=15, redeem_rate=1.3, redeem_prob=1,
                           rddrift=20, rdlmt=60, rvld=30, rvsd=15, revise_rate=0.85,
                           revise_prob=1, rvdrift=20, rvlmt=90, convert_maturity=0):
        self.rdld = rdld
        self.rdsd = rdsd
        self.redeem_rate = redeem_rate
        self.redeem_prob = redeem_prob
        self.rddrift = rddrift
        self.rdlmt = rdlmt
        self.rvld = rvld
        self.rvsd = rvsd
        self.revise_rate = revise_rate
        self.revise_prob = revise_prob
        self.rvdrift = rvdrift
        self.rvlmt = rvlmt
        self.convert_maturity = convert_maturity

        zeros_tensor = torch.zeros((self.simulation_rounds, self.no_of_slice), device=self.device, requires_grad=True)
        self.check_redeem = zeros_tensor.clone()
        self.limited_status = zeros_tensor.clone()
        self.start_points = zeros_tensor.clone()
        self.check_revise = zeros_tensor.clone()
        self.K_price = torch.full((self.simulation_rounds, self.no_of_slice), self.K).to(self.device)   # type: ignore

        tensors_to_device = [self.check_redeem, self.limited_status, self.start_points, self.K_price, self.check_revise]
        for tensor in tensors_to_device:
            tensor.to(self.device)

    def ridge_regression(self, X, Y, lambda_:float=100):
        I = torch.eye(X.shape[1]).to(self.device)
        YY = Y.reshape(-1, 1)
        X_transpose = X.transpose(1, 0)
        XTX = X_transpose @ X
        XTY = X_transpose @ YY

        beta = torch.linalg.pinv(XTX+lambda_*I) @ XTY
        
        return torch.squeeze(X @ beta)
    
    def polynomial_regression(self, x, y, degree, alpha=1e-6):
        def scale(x):
            x_min = x.min()
            x_max = x.max()
            if x_min == x_max:
                return torch.zeros_like(x)
            return 2 * (x-x_min) / (x_max-x_min) - 1
        
        def chebyshev_basis(x, degree):
            n_samples = x.shape[0]
            basis = torch.empty((n_samples, degree + 1), device=x.device, dtype=x.dtype)
            
            basis[:, 0] = 1.0  # T0(x) = 1
            if degree > 0:
                basis[:, 1] = x  # T1(x) = x
                
            for i in range(2, degree + 1):
                # 递归公式：Tn(x) = 2x * Tn-1(x) - Tn-2(x)
                basis[:, i] = 2 * x * basis[:, i-1] - basis[:, i-2]
                
            return basis

        x_normalized = scale(x)
        basis = chebyshev_basis(x_normalized, degree)
        continuation_value = self.ridge_regression(basis, y, alpha)
        return continuation_value
    
    def convertible_bond_value(self, poly_degree=2):
        """
        定价循环以下过程：
        1. 判断是否下修or赎回
        2. 计算内在价值
        3. 提前赎回判断
        """
        def one_prob(prob, n_samples):
            """
            根据给定的概率 prob，生成 n_samples 个 0 或 1
            """
            # 生成 0 到 1 之间的随机数
            rand = torch.rand(n_samples)
            # 如果随机数小于概率值，则结果为 1，否则为 0
            return (rand < prob).long()
        zero_tensor = torch.tensor(0, device=self.device)
        self.dis_factor = torch.zeros((self.simulation_rounds, self.no_of_slice), device=self.device, requires_grad=True)
        for i in range(self.rdld, self.no_of_slice - self.rdlmt):
            if i > self.convert_maturity:
                rd_slice = slice(i - self.rdld, i)
                rd_conditions_array = self.redeem_conditions(self.price_array[:, rd_slice],
                                                             self.K_price[:, i] * self.redeem_rate,
                                                             self.rdsd,
                                                             self.start_points[:, rd_slice].sum(axis=1),# type: ignore
                                                             self.limited_status[:, i],
                                                             self.check_redeem[:, i-1])
                redeem_judge = torch.where(rd_conditions_array,
                                           one_prob(self.redeem_prob, self.simulation_rounds).to(self.device),
                                           zero_tensor)
                # 触发赎回当日start_points为1
                # 赎回和下修不能同时触发
                # 触发赎回后，未来一段时间都不能进行赎回
                self.start_points[:, i] = torch.where(rd_conditions_array, 1, 0)
                # 触发赎回而不选择赎回的话，则设置未来一段时间（rdlmt）limit_status为1，表示静默期不会再赎回, 感觉和上一句重复
                self.limited_status[:, i+1: i+self.rdlmt][(self.start_points[:,i]==1) * (redeem_judge==0)] = 1
                self.check_redeem[:, i + self.rddrift:][redeem_judge == 1] = 1

            rv_slice = slice(i - self.rvld, i)
            rv_conditions_array = self.revise_conditions(self.price_array[:, rd_slice],
                                                         self.K_price[:, i] * self.revise_rate,
                                                         self.rvsd,
                                                         self.start_points[:, rv_slice].sum(axis=1),    # type: ignore
                                                         self.limited_status[:, i],
                                                         self.check_redeem[:, i-1])
            # 若触发下修，根据下修的概率决定是否下修
            self.check_revise[:, i] = torch.where(rv_conditions_array,
                                                  one_prob(self.revise_prob, self.simulation_rounds).to(self.device),
                                                  zero_tensor)
            # 触发下修则当日start_points为-1
            self.start_points[:, i] = torch.where(rv_conditions_array, -1, 0)
            # 若触发下修但不下修，limited_status设置为-1
            self.limited_status[:, i+1: i+self.rvlmt][(self.start_points[:, i]==-1)*(self.check_revise[:, i]==0)] = -1
            # 更新下修后的转股价格
            revise_K = torch.maximum(self.price_array[:, i-1], self.price_array[:, i-21: i-1].mean(axis=1)).to(self.device).unsqueeze(dim=1) # type:ignore
            # self.revise_K = revise_K
            self.K_price[:, i+self.rvdrift:][self.check_revise[:, i]==1] = revise_K[self.check_revise[:, i] == 1]
        
        # 计算贴现因子
        rfr_tensor = torch.tensor(self.rfr, device=self.device)
        self.dis_factor = torch.where(self.check_redeem == 0, torch.exp(-rfr_tensor/252),
                                      torch.tensor(1, device=self.device))
        # 计算票息未来现金流
        # 转债在到期/赎回前存续的天数
        future_rate = self.no_of_slice - self.check_redeem.sum(axis=1) # type: ignore
        # 票息贴现
        dis_factor_forward = torch.where(self.check_redeem==0,  
                                         torch.exp(self.rfr * (future_rate.unsqueeze(1)-torch.arange(self.no_of_slice, device=self.device))/252),
                                                               torch.tensor(1, device=self.device))  # type: ignore
        # 把票息折现到当日以判断存续价值
        self.coupon_future_array = torch.where(self.check_redeem==0,
                                               self.coupon_array * dis_factor_forward,
                                               torch.tensor(0, device=self.device))
        self.intrinsic_val = 100 / self.K_price * (self.price_array - self.K_price)
        self.intrinsic_val = torch.nn.functional.softplus(self.intrinsic_val) * self.likelihood_ratio + 100 \
                                + torch.cumsum(self.coupon_future_array, dim=1).to(self.device)
        # 如果今天发生了赎回，那么这笔资产的价值就被锁定在“触发赎回前那一刻”的水平。
        self.intrinsic_val_shift = torch.roll(self.intrinsic_val, 1, dims=-1)
        self.intrinsic_val = torch.where(self.check_redeem==1, self.intrinsic_val_shift, self.intrinsic_val)
        
        self.value_matrix = torch.zeros_like(self.intrinsic_val)
        self.value_matrix[:, -1] = self.intrinsic_val[:, -1]

        for t in range(self.no_of_slice-2, 0, -1):
            # LSM 解决最优时停问题
            continuation_value = self.polynomial_regression(self.price_array[:, t],
                                                            (self.value_matrix[:, t+1] * self.dis_factor[:, t]).to(torch.float32),
                                                            poly_degree)
            mask = torch.logical_and(self.intrinsic_val[:,t]>continuation_value,
                                     torch.tensor(t>self.convert_maturity, dtype=torch.bool))
            self.value_matrix[:, t] = torch.where(mask, self.intrinsic_val[:,t],
                                                  self.value_matrix[:, t+1] * self.dis_factor[:, t])
        self.convertible_bond_val = torch.mean(self.value_matrix[:, 1] * self.dis_factor[:, 1])
        return self.convertible_bond_val
    
if __name__ == "__main__":
    # --- 模拟输入数据 ---
    # 市场参数
    r = 0.02             # 无风险利率 2%
    S0 = 100.0           # 初始股价 100
    K = 100.0            # 初始转股价 100
    T = 2.0              # 剩余年限期限 3 年
    mue = 0.05           # 真实测度下的漂移率 5%
    # sigma = torch.tensor([0.25]) # 波动率 25%
    sigma = 0.25

    # 票息设置 (假设 6 年期，当前是第 1 年)
    # 格式: '0.5, 0.8, 1.0, 1.5, 2.0, 102.0' (最后一年带面值)
    coupon_str = "1.0, 1.5, 2.0, 102.5" 

    # 实例化
    model = MonteCarloOptionPricing(
        r=r, S0=S0, K=K, T=T, mue=mue, sigma=sigma, 
        simulation_rounds=5000, # 路径数，验证时可先用较小值
        fix_random_seed=True
    )

    # 1. 运行股价模拟
    # 假设一年付息一次(252天)，下次派息在 252 天后
    model.stock_price_simulation(
        coupon=coupon_str, 
        payment_year=3, 
        payment_maturity=252, 
        payment_per_year=252
    )

    # 2. 初始化转债条款信息
    model.initialized_cbinfo(
        rdld=30, rdsd=15, redeem_rate=1.3,   # 30天内15天价格 > 130 赎回
        rvld=30, rvsd=15, revise_rate=0.85,  # 30天内15天价格 < 85 下修
        rdlmt=60, rvlmt=90                   # 静默期
    )

    # 3. 计算可转债价值
    cb_price = model.convertible_bond_value(poly_degree=3)

    print(f"--- 模拟测试结果 ---")
    print(f"期初股价: {S0}, 初始转股价: {K}")
    print(f"模拟计算出的可转债理论价值: {cb_price.item():.4f}")