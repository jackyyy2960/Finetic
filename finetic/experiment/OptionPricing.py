import torch

def monte_carlo_option_pricing(S0, K, T, r, sigma, sims=1_000_000):
    S0 = torch.tensor(S0, dtype=torch.float, device='mps', requires_grad=True)
    K = torch.tensor(K, dtype=torch.float, device='mps')
    T = torch.tensor(T, dtype=torch.float, device='mps', requires_grad=True)
    r = torch.tensor(r, dtype=torch.float, device='mps')
    sigma = torch.tensor(sigma, dtype=torch.float, device='mps', requires_grad=True)

    torch.manual_seed(2026)
    z = torch.randn(sims, device='mps')
    drift = (r - 0.5*sigma**2) * T
    diffusion = sigma*torch.sqrt(T)*z
    ST = S0*torch.exp(drift + diffusion)

    payoffs = torch.clamp(ST-K, min=0)
    option_price = torch.mean(payoffs/torch.exp(-r*T))
    se = payoffs.std() / torch.sqrt(torch.tensor(sims, dtype=torch.float, device='mps'))

    grads = torch.autograd.grad(option_price, [S0, sigma, T], create_graph=True)
    delta = grads[0]
    vega = grads[1]
    theta = -grads[2] # Theta 通常定义为对时间的负导数

    # 计算 Gamma (二阶导: d^2Price / dS^2)
    # gamma = torch.autograd.grad(delta, S0)[0]
    greeks = {
        "Delta": delta.item(),
        # "Gamma": gamma.item(),
        "Vega": vega.item(),
        "Theta": theta.item()
    }

    return option_price, se, greeks

for i in [1_000, 10_000, 100_000]:
    params = {
        "S0": 100.0,      # 标的资产现价
        "K": 105.0,       # 执行价格
        "T": 1.0,         # 到期时间 (年)
        "r": 0.05,        # 无风险利率
        "sigma": 0.2,     # 波动率
        "sims": i
    }

    price, se, greeks = monte_carlo_option_pricing(**params)
    print(f"欧式看涨期权价格: {price.item():.4f}")
    print(f"标准误差：{se.item():.4f}")
    print("希腊字母：")
    for greek, value in greeks.items():
        print(f"  {greek}: {value:.4f}")
