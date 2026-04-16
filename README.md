# sun2024-core（`D:\4.16`）

名义结晶矩模型下的**收缩视界 NMPC 闭环**演示工程：真实仿真与控制器内部预测使用**同一套**动力学；量测为**全状态、无滤波**；**不含** MOO/AHP、EKF、植物参数漂移与在线参数更新。

**数学排版约定（全文统一）**：行内用 `$...$`，独立公式单独一段用 `$$...$$`（GitHub 等常见渲染器均支持）。分量之间只用英文逗号 + `\,` 薄空格；**不要用** `,\;` 或逗号后换行再接分号，否则易被渲染成「`,;`」等怪符号。

---

## 目录结构（源码）

| 路径 | 说明 |
|------|------|
| `sun2024_core/` | 可安装 Python 包 |
| `run_closed_loop.py` | 仓库根目录一键演示脚本（可不依赖 `.npz`） |
| `tests/test_smoke.py` | 冒烟测试 |
| `pyproject.toml` | 包元数据与入口 `sun2024-core` |
| `requirements.txt` | 依赖列表（与 `pyproject.toml` 大致一致） |

---

## 环境与安装

```powershell
cd D:\4.16
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

依赖：`numpy`、`scipy`、`matplotlib`（见 `pyproject.toml`）。

---

## 决策向量与 `.npz`

决策向量 **`u`**（`np.ndarray`，一维，`dtype=float64`）与历史 Step1 及 `unpack(x, mt)` 一致：前三个标量为 $r_{\mathrm{seed}},\, t_0,\, t_f$，其后 $m_t$ 个分量为各段温降 $\Delta T_1,\,\ldots,\,\Delta T_{m_t}$。

$$
\mathbf{u} = \bigl( r_{\mathrm{seed}},\, t_0,\, t_f,\, \Delta T_1,\, \ldots,\, \Delta T_{m_t} \bigr) \in \mathbb{R}^{3+m_t}
$$

- **`r_seed`**：加晶种负荷比（无量纲，与 `initial_seeded_state` 中质量衡算一致）。
- **`t0`**：初始温度 $[\mathrm{K}]$（代码变量名 `t0`，物理含义为批起点温度 $T(0)$）。
- **`tf`**：批总时长 $[\mathrm{s}]$（代码第三分量；与 `simulate_batch` 中批长一致）。
- **$\Delta T_k$**：名义批在 $m_t$ 个等大时段上的**温降**（通常为负；分段线性 $T(t)$ 由这些增量决定）。

**`mt`**（分段数）可由长度推断：`mt = len(u) - 3`（见 `mt_from_u`）。

`.npz` 文件需包含键 **`u`** 或 **`u_opt`**（见 `load_schedule_npz`）。

---

## 闭环逻辑要点

1. **控制目标**：对整批名义开环仿真一次，得到终点 $\mu_0,\mu_3$，从而得到跟踪目标 **L43** $= (\mu_3/\mu_0)^{1/3}$（见 `nominal_terminal_targets`）。
2. **第一个控制周期**：施加的 $\Delta T$ 为**名义降温曲线**在 $[0,\Delta t]$ 上的温变（`nominal_dT_over_interval`），**不调用** `nmpc_step`；从第二步起用 NMPC。
3. **控制步**：$\Delta t = t_f / M_{\mathrm{ctr}}$，`M_ctr = p.mctr_steps`。
4. **名义对比曲线**：返回字典中带 `T_nominal_trace`、`ratio_nominal_trace`、`c_nominal_trace` 等与闭环同时间网格的参考量，便于绘图对比。

---

## 运行方式

**根目录演示（可选 `.npz`）**

```powershell
cd D:\4.16
python run_closed_loop.py
python run_closed_loop.py -s "D:\4.16\step1_terminal_targets.npz" --mctr 12
python run_closed_loop.py --live
python run_closed_loop.py --show
```

**安装后的 CLI**

```powershell
sun2024-core --schedule "D:\4.16\step1_terminal_targets.npz" --mctr 12
sun2024-core --schedule "...\file.npz" --fig-dir "D:\out_figs" --show
```

**Python API**

```python
from sun2024_core import SimParams, closed_loop_demo, run_closed_loop, pack
import numpy as np

p = SimParams()
p.mctr_steps = 12
u = pack(0.04, 333.15, 3600.0, np.full(p.mt_segments, -12.0 / p.mt_segments))
out = closed_loop_demo(p, u, live_plot=False)

out2 = run_closed_loop(r"D:\4.16\step1_terminal_targets.npz", p=SimParams(), mctr_steps=12)
```

**测试**

```powershell
cd D:\4.16
python -m unittest discover -s tests -p "test_*.py" -v
```

---

## 出图与字体

- 图由 `sun2024_core/plotting.py` 生成；默认保存到 `outputs/figures/`（`run_closed_loop.py`）或 `.npz` 旁的 `outputs/figures/`（`cli`）。
- `_configure_matplotlib_font()`：在 **Windows** 下尝试从 `%WINDIR%\Fonts` **注册**常见字体（如微软雅黑、黑体等），并设置 `sans-serif` 优先列表；**图中标签当前以英文为主**，避免缺字形/乱码。
- 若仍异常：检查是否使用 `MPLBACKEND=Agg`、以及系统字体是否完整。

---

## `closed_loop_demo` 返回字典（主要键）

| 键 | 含义 |
|----|------|
| `y_final` | 仿真终点状态 $[\mu_0,\mu_1,\mu_2,\mu_3,c]$ |
| `tf`, `dt_ctrl` | 批时长、控制步长 |
| `t_sample` | 采样时间轴（长度 `mctr_steps+1`） |
| `t_ctrl` | 各控制步结束时刻（长度 `mctr_steps`） |
| `T_trace` | 闭环温度轨迹 |
| `T_nominal_trace` | 名义开环 `T(t)` 在 `t_sample` 上的值 |
| `ratio_trace` | 各步末 **L43**（闭环），长度 `mctr_steps` |
| `ratio_plant_trace` | **L43**（闭环）在 `t_sample` 上由 $\mu_0,\mu_3$ 计算 |
| `ratio_nominal_trace` | 名义开环 **L43** 在 `t_sample` 上（插值） |
| `ratio_target` | NMPC 跟踪的终点 **L43** 目标 |
| `c_trace` / `c_nominal_trace` | 液相浓度闭环 / 名义 |
| `u_applied` | 每步施加的 $\Delta T$（第一步为名义，其后为 NMPC 首动） |
| `mu0_trace`, `mu3_trace`, `c_trace` | 闭环矩与浓度历史 |
| `t_nominal_batch`, `y_nominal_batch` | 名义开环仿真原始时间网格与状态 |
| `targets` | `(mu0_t, mu3_t)` 名义终点矩目标 |

---

# 各 `.py` 文件说明

以下仅覆盖**本仓库自有**源码（不含 `.venv`、不含第三方库）。

---

## `sun2024_core/__init__.py`

**作用**：包入口；导出公共 API 与版本号 `__version__`。

| 符号 | 类型 | 作用 |
|------|------|------|
| `ScheduleBundle` | 数据类 | 见 `api.py` |
| `SimParams` | 数据类 | 见 `params.py` |
| `closed_loop_demo` | 函数 | 见 `closed_loop.py` |
| `load_schedule_npz` / `load_step1_npz` | 函数 | 见 `api.py` |
| `run_closed_loop` / `run_step2` / `run_step2_closed_loop` | 函数 | 见 `api.py` |
| `mt_from_u`, `pack`, `unpack` | 函数 | 见 `decision.py` |
| `nmpc_step` | 函数 | 见 `nmpc.py` |
| `__all__` | 列表 | 公开导出名称 |
| `__version__` | `str` | 当前包版本 |

---

## `sun2024_core/__main__.py`

**作用**：支持 `python -m sun2024_core`，转调 `cli.main()`。

| 符号 | 作用 |
|------|------|
| （模块级）`if __name__ == "__main__"` | 调用 `main()` |

---

## `sun2024_core/params.py`

**作用**：集中定义仿真与 NMPC 用的**物理参数与场景参数**（数据类），无计算逻辑。

| 符号 | 类型 | 作用 |
|------|------|------|
| `Kinetics` | `@dataclass` | 结晶动力学：成核/生长 prefactor 与指数、`rho_c`、`k_v` |
| `SolubilityPoly` | `@dataclass` | 溶解度多项式 $C^*(T)=a_2T^2+a_1T+a_0$ |
| `NmpcWeights` | `@dataclass` | NMPC 目标权重：`w_target`、`w_du_base` |
| `SimParams` | `@dataclass` | 总参数容器：`kinetics`、`sol`、`nmpc`、`batch_volume`、`mt_segments`、`mctr_steps`、`seed_l_um`、`c_sat_init_factor` |

---

## `sun2024_core/decision.py`

**作用**：决策向量 **`u`** 的打包/解包，以及由长度推断分段数 **`mt`**。

| 函数 | 作用 |
|------|------|
| `mt_from_u(u)` | 由 `len(u)` 得 `mt=len(u)-3`；长度不合法时抛 `ValueError` |
| `unpack(x, mt)` | 拆出 `r_seed, t0, tf, delta_ts`（`delta_ts` 长度 `mt`） |
| `pack(r_seed, t0, tf, delta_ts)` | 拼回一维 `u` |

---

## `sun2024_core/seeded_init.py`

**作用**：由加晶种假设构造初始状态向量 **`y0`**。

| 函数 | 作用 |
|------|------|
| `initial_seeded_state(p, r_seed, t0, *, l_seed_um=None, c_sat_init_factor=None)` | 返回 `y0=[μ0,μ1,μ2,μ3,c]`；单分散粒径 `L`；`c0` 由饱和浓度乘因子得到；用 `batch_volume` 与 `k_v, rho_c` 关联 `μ3` |

---

## `sun2024_core/plant.py`

**作用**：**5 矩 + 液相浓度** ODE、分段线性 `T(t)`、批仿真与 NMPC 子视界仿真、L43 与单步推进。

| 函数 | 作用 |
|------|------|
| `csat(T, sol)` | 计算 $C^*(T)$ |
| `sigma_of(T, c, sol)` | 过饱和度 $\sigma=\max(0,c/c_{\mathrm{sat}}-1)$ |
| `rhs(t, y, T_of_t, kin, sol)` | 矩模型右端项 $\dot{y}$ |
| `nominal_dT_over_interval(t_start, duration, tf_batch, T0_init, delta_ts)` | 名义 `T(t)` 在 $[t_{\mathrm{start}},\,t_{\mathrm{start}}+\mathrm{duration}]$ 上的 $T_{\mathrm{end}}-T_{\mathrm{start}}$ |
| `temperature_piecewise(t, t0, tf, T0, delta_ts)` | 分段线性温度轨迹 `T(t)`（批长 `tf` 均分为 `len(delta_ts)` 段） |
| `simulate_batch(...)` | 在 `[t_span_start,t_span_end]` 上以批尺度 `[0,tf_batch]` 的降温曲线积分；返回 `(t_hist, y_hist)` |
| `simulate_local_profile(...)` | NMPC 子问题：局部视界 `duration` 上的分段温降向量积分 |
| `ratio_l43(mu0, mu3)` | 标量 L43 $=(\mu_3/\mu_0)^{1/3}$ |
| `ratio_l43_vec(mu0, mu3)` | 向量版 L43 |
| `advance_one_segment(...)` | 施加**一个**控制步长内的常值 $\Delta T$ 段，返回新状态与 `T_end=T_start+ΔT` |

---

## `sun2024_core/control_targets.py`

**作用**：由名义开环批运行得到 NMPC **终点跟踪目标**（$\mu_0,\mu_3$ 与 L43）。

| 函数 | 作用 |
|------|------|
| `nominal_terminal_targets(u, p)` | `unpack` → `initial_seeded_state` → `simulate_batch` 全批 → 返回 `(mu0_t, mu3_t, ratio_l43(...))` |

---

## `sun2024_core/nmpc.py`

**作用**：单步 **SLSQP** NMPC：在剩余时域上优化分段 $\Delta T$ 序列，终端匹配 `ratio_target`，并带控制增量惩罚。

| 函数 | 作用 |
|------|------|
| `control_increments(delta_ts)` | 惩罚 $\sum \Delta T^2$ 或 $\sum (\Delta T_i-\Delta T_{i-1})^2$（长度 1 时为平方和） |
| `nmpc_step(y, t_k, T_cur, tf, _T0_batch, _r_seed, p, mu0_target, mu3_target, u_prev_delta)` | 返回 `(u_opt_segments, objective_value)`；内部仅用 `p.kinetics` 预测；边界 $\Delta T\in[-25,0]$ |

---

## `sun2024_core/closed_loop.py`

**作用**：组装**闭环主循环**：首步名义 $\Delta T$，后续 `nmpc_step`；记录轨迹；生成名义对比曲线数据。

| 函数 | 作用 |
|------|------|
| `closed_loop_demo(p, u_schedule, *, live_plot=False, live_pause_s=0.08)` | 主入口；返回见上文「返回字典」；`live_plot=True` 时调用 `LiveClosedLoopPlot` |

---

## `sun2024_core/plotting.py`

**作用**：Matplotlib **字体配置**、闭环结果**静态图**与**实时刷新**图。

| 符号 | 作用 |
|------|------|
| `_configure_matplotlib_font()` | 配置 `rcParams`；Windows 下尝试 `addfont` 注册系统字体 |
| `_can_show_interactive()` | 当前后端是否适合弹窗交互 |
| `LiveClosedLoopPlot` | 类：`__init__` 建 2×2 子图；`update(...)` 每步刷新曲线；`close()` 关闭 |
| `plot_closed_loop(out, *, save_path=None, show=True, dpi=120)` | 总览四宫格：$T$、L43、$c$、$\Delta T$ |
| `plot_control_increments(out, *, save_path=None, show=False, dpi=120)` | $\Delta T$  stem 图 |

---

## `sun2024_core/interfaces.py`

**作用**：`typing.Protocol`，便于替换闭环实现。

| 符号 | 作用 |
|------|------|
| `ClosedLoopRunner` | 协议：`(p, u, *, live_plot, live_pause_s) -> dict[str, Any]` |

---

## `sun2024_core/api.py`

**作用**：**加载 `.npz`** 与 **一键 `run_closed_loop`**；自动用 `mt_from_u` 对齐 `mt_segments`。

| 符号 | 作用 |
|------|------|
| `ScheduleBundle` | 数据类：`u` 与可选 `jmin`/`jmax` |
| `load_schedule_npz(path)` | 读 `u`/`u_opt`；缺键抛 `KeyError` |
| `run_closed_loop(schedule_npz, *, p=None, runner=None, live_plot=False, live_pause_s=0.12, mctr_steps=None)` | 调 `runner`（默认 `closed_loop_demo`） |
| `load_step1_npz` | `load_schedule_npz` 别名 |
| `run_step2` / `run_step2_closed_loop` | `run_closed_loop` 别名 |

---

## `sun2024_core/cli.py`

**作用**：命令行入口（`sun2024-core` / `python -m sun2024_core`）。

| 函数 | 作用 |
|------|------|
| `main()` | 解析 `--schedule`（必填）、`--mctr`、`--live`、`--show`、`--fig-dir`；调用 `run_closed_loop`；保存图；可选 `plt.show(block=True)` |

---

## `run_closed_loop.py`（仓库根目录）

**作用**：**不安装包**也可运行：把项目根加入 `sys.path` 后调用 `sun2024_core`。

| 函数 | 作用 |
|------|------|
| `main()` | 解析 `-s/--schedule`、`--mctr`、`--live`、`--show`；无 `-s` 时用内置 `pack(...)` 演示 `u`；打印指标并保存图到 `D:\4.16\outputs\figures` |

---

## `tests/test_smoke.py`

**作用**：`unittest` 冒烟：闭环可跑、`.npz` 路径可跑、`mt_from_u` 正确。

| 符号 | 作用 |
|------|------|
| `TestSmoke.test_mt_from_u` | 断言 `pack` 后 `mt_from_u` 为 3 |
| `TestSmoke.test_run_closed_loop_from_npz` | 临时 `.npz` + `run_closed_loop` |
| `TestSmoke.test_closed_loop_runs` | `closed_loop_demo` 步数与 `ratio_target` 一致 |

---

## 模块依赖关系（简图）

```
params ─┬─► seeded_init ──► plant ──► control_targets
        │                      ▲
        └─► decision ──────────┴─► closed_loop ◄── nmpc
                │                      │
                └─► api ─► cli / __main__          plotting
```

---

## 许可与出处

本目录代码由早期 `sun2024_nmpc` / `sun2024_step2` 等工作流**精简**而来；动力学方程与参数默认值以包内 `params.py` / `plant.py` 为准。
