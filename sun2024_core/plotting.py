"""闭环结果可视化（无动力学漂移曲线）。"""

from __future__ import annotations

import os
import platform
from pathlib import Path

import matplotlib
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np


def _configure_matplotlib_font() -> None:
    """注册 Windows 常见字体并固定 sans-serif；图中文字使用英文以避免缺字/乱码。"""
    matplotlib.rcParams["axes.unicode_minus"] = False
    matplotlib.rcParams["font.family"] = "sans-serif"
    if platform.system() == "Windows":
        windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
        for name in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf", "simsun.ttc", "seguiemj.ttf"):
            fp = windir / "Fonts" / name
            if fp.is_file():
                try:
                    fm.fontManager.addfont(str(fp))
                except (OSError, RuntimeError, ValueError):
                    continue
    matplotlib.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "SimSun",
        "Segoe UI",
        "DejaVu Sans",
    ]


_configure_matplotlib_font()


def _can_show_interactive() -> bool:
    return matplotlib.get_backend().lower() not in ("agg", "svg", "pdf", "ps")


class LiveClosedLoopPlot:
    """控制步内刷新 2×2 图窗（需交互式 Matplotlib 后端）。"""

    def __init__(self, ratio_target: float, tf: float, *, pause_s: float = 0.08) -> None:
        if not _can_show_interactive():
            raise RuntimeError(
                "Live plot needs an interactive backend (do not set MPLBACKEND=Agg). "
                "Use TkAgg/QtAgg or run from a normal terminal."
            )
        self.ratio_target = ratio_target
        self.tf = max(float(tf), 1e-9)
        self.pause_s = float(pause_s)
        plt.ion()
        self.fig, self.axs = plt.subplots(2, 2, figsize=(10, 7), constrained_layout=True)
        ax00, ax01, ax10, ax11 = self.axs.ravel()
        (self._ln_T_plant,) = ax00.plot([], [], "b-o", ms=4, lw=1.2, label="Closed-loop")
        (self._ln_T_nom,) = ax00.plot([], [], color="0.45", ls="--", lw=1.6, label="Nominal schedule")
        ax01.axhline(ratio_target, color="C1", ls=":", lw=1.5, label="Terminal L43 target")
        (self._ln_r_plant,) = ax01.plot([], [], "C0-o", ms=4, lw=1.2, label="L43 closed-loop")
        (self._ln_r_nom,) = ax01.plot([], [], color="0.45", ls="--", lw=1.6, label="L43 nominal")
        (self._ln_c,) = ax10.plot([], [], "g-s", ms=4, lw=1.2, label="Closed-loop")
        (self._ln_c_nom,) = ax10.plot([], [], color="0.45", ls="--", lw=1.4, label="Nominal")
        (self._ln_u,) = ax11.plot([], [], "C2-o", ms=4, lw=1.2, label=r"$\Delta T$")

        ax00.set_title("T [K]")
        ax00.set_xlabel("t [s]")
        ax00.legend(loc="best", fontsize=7)
        ax00.grid(True, alpha=0.3)
        ax01.set_ylabel(r"$(\mu_3/\mu_0)^{1/3}$")
        ax01.set_xlabel("t [s]")
        ax01.set_title("L43 (size proxy)")
        ax01.legend(loc="best", fontsize=7)
        ax01.grid(True, alpha=0.3)
        ax10.set_ylabel(r"$c_{\mathrm{sol}}$")
        ax10.set_xlabel("t [s]")
        ax10.set_title("Liquid concentration")
        ax10.legend(loc="best", fontsize=7)
        ax10.grid(True, alpha=0.3)
        ax11.set_ylabel(r"$\Delta T$ [K]")
        ax11.set_xlabel("t [s]")
        ax11.set_title("Applied cooling increment")
        ax11.legend(loc="best", fontsize=7)
        ax11.grid(True, alpha=0.3)
        for ax in (ax00, ax01, ax10, ax11):
            ax.set_xlim(0.0, self.tf)

    def update(
        self,
        *,
        t_sample: np.ndarray,
        T_plant: np.ndarray,
        T_nominal: np.ndarray,
        t_ctrl: np.ndarray,
        ratio_plant: np.ndarray,
        ratio_nominal: np.ndarray,
        c_trace: np.ndarray,
        u_applied: np.ndarray,
        step_idx: int,
        n_steps: int,
        u_last: float,
        c_nominal: np.ndarray | None = None,
    ) -> None:
        self._ln_T_plant.set_data(t_sample, T_plant)
        self._ln_T_nom.set_data(t_sample, T_nominal)
        self._ln_r_plant.set_data(t_sample, ratio_plant)
        self._ln_r_nom.set_data(t_sample, ratio_nominal)
        self._ln_c.set_data(t_sample, c_trace)
        if c_nominal is not None and len(c_nominal) == len(t_sample):
            self._ln_c_nom.set_data(t_sample, c_nominal)
        self._ln_u.set_data(t_ctrl, u_applied)
        for ax in self.axs.ravel():
            ax.relim()
            ax.autoscale_view(scalex=False, scaley=True)
            ax.set_xlim(0.0, self.tf)
        self.fig.suptitle(
            f"Closed-loop (live)  step {step_idx}/{n_steps}  applied dT = {u_last:.6g} K",
            fontsize=11,
        )
        self.fig.canvas.draw_idle()
        plt.pause(self.pause_s)

    def close(self) -> None:
        plt.close(self.fig)
        plt.ioff()


def plot_closed_loop(
    out: dict,
    *,
    save_path: str | Path | None = None,
    show: bool = True,
    dpi: int = 120,
) -> plt.Figure:
    """绘制 ``closed_loop_demo`` 返回字典：温度、L43、浓度、施加的 ΔT；叠加名义开环轨迹便于对比。"""
    t_s = np.asarray(out["t_sample"])
    t_c = np.asarray(out["t_ctrl"])
    T = np.asarray(out["T_trace"])
    T_nom = np.asarray(out["T_nominal_trace"]) if "T_nominal_trace" in out else None
    r_plant = np.asarray(out["ratio_plant_trace"]) if "ratio_plant_trace" in out else None
    r_nom = np.asarray(out["ratio_nominal_trace"]) if "ratio_nominal_trace" in out else None
    r = np.asarray(out["ratio_trace"])
    r_tar = float(out["ratio_target"])
    c_tr = np.asarray(out["c_trace"])
    c_nom = np.asarray(out["c_nominal_trace"]) if "c_nominal_trace" in out else None
    u = np.asarray(out["u_applied"])

    fig, axes = plt.subplots(2, 2, figsize=(10, 7), constrained_layout=True)
    ax00, ax01, ax10, ax11 = axes.ravel()

    ax00.plot(t_s, T, "b-", lw=1.5, marker="o", ms=3, label="Closed-loop")
    if T_nom is not None and T_nom.shape == t_s.shape:
        ax00.plot(t_s, T_nom, color="0.45", ls="--", lw=1.6, label="Nominal schedule")
    ax00.set_ylabel("T [K]")
    ax00.set_xlabel("t [s]")
    ax00.set_title("Solution temperature")
    ax00.legend(loc="best", fontsize=8)
    ax00.grid(True, alpha=0.3)

    ax01.axhline(r_tar, color="C1", ls=":", lw=1.5, label="Terminal target (nominal batch)")
    if r_plant is not None and r_plant.shape == t_s.shape:
        ax01.plot(t_s, r_plant, "C0-", lw=1.2, marker="o", ms=3, label="L43 closed-loop")
    else:
        ax01.plot(t_c, r, "C0-o", lw=1.2, ms=4, label="L43 closed-loop (step end)")
    if r_nom is not None and r_nom.shape == t_s.shape:
        ax01.plot(t_s, r_nom, color="0.45", ls="--", lw=1.6, label="L43 nominal")
    ax01.set_ylabel(r"$(\mu_3/\mu_0)^{1/3}$")
    ax01.set_xlabel("t [s]")
    ax01.set_title("L43 (size proxy)")
    ax01.legend(loc="best", fontsize=8)
    ax01.grid(True, alpha=0.3)

    ax10.plot(t_s, c_tr, "g-", lw=1.5, marker="s", ms=3, label="Closed-loop")
    if c_nom is not None and c_nom.shape == t_s.shape:
        ax10.plot(t_s, c_nom, color="0.45", ls="--", lw=1.6, label="Nominal schedule")
    ax10.set_ylabel(r"$c_{\mathrm{sol}}$")
    ax10.set_xlabel("t [s]")
    ax10.set_title("Liquid concentration")
    ax10.legend(loc="best", fontsize=8)
    ax10.grid(True, alpha=0.3)

    ax11.plot(t_c, u, "C2-o", ms=3, label=r"$\Delta T$")
    ax11.set_ylabel(r"$\Delta T$ [K]")
    ax11.set_xlabel("t [s]")
    ax11.set_title(r"Applied $\Delta T$ (nominal 1st step, then NMPC)")
    ax11.legend(loc="best", fontsize=8)
    ax11.grid(True, alpha=0.3)

    fig.suptitle("Crystallization: closed-loop NMPC vs nominal open-loop reference", fontsize=12)

    if save_path is not None:
        path = Path(save_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=dpi)

    if show and _can_show_interactive():
        plt.show()
    else:
        plt.close(fig)

    return fig


def plot_control_increments(
    out: dict,
    *,
    save_path: str | Path | None = None,
    show: bool = False,
    dpi: int = 120,
) -> plt.Figure:
    """每步施加温降的 stem 图。"""
    t_c = np.asarray(out["t_ctrl"])
    u = np.asarray(out["u_applied"])
    fig, ax = plt.subplots(figsize=(8, 3), constrained_layout=True)
    ax.stem(t_c, u, basefmt=" ")
    ax.axhline(0.0, color="k", lw=0.5)
    ax.set_xlabel("t [s] (segment end)")
    ax.set_ylabel(r"$\Delta T$ [K] per step")
    ax.set_title(r"Applied $\Delta T$ (1st step nominal, then NMPC)")
    ax.grid(True, alpha=0.3)
    if save_path is not None:
        path = Path(save_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=dpi)
    if show and _can_show_interactive():
        plt.show()
    else:
        plt.close(fig)
    return fig
