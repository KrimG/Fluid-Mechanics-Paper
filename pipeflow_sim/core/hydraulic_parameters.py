"""
hydraulic_parameters.py
Responsibility: hold ALL physical / numerical inputs and the quantities derived
from them (A, dx, dt, B, R, K_L ...). No time stepping happens here.

Discharge convention (Phase 1 audit, C2):
    B = a/(g A)               [s/m^2]
    R = f dx/(2 g D A^2)      [s^2/m^5]
Every value flagged PLACEHOLDER below is a numerical test-case value,
NOT measured data.
"""
from __future__ import annotations
from dataclasses import dataclass, replace, asdict, fields
from typing import Optional, Tuple
import math

G = 9.81  # m/s^2  (value used in the Phase 1 audit; PLACEHOLDER-grade constant)


@dataclass
class HydraulicParameters:
    # --- pipe (PLACEHOLDER test case) ---
    L: float = 1000.0          # m
    D: float = 0.2             # m
    a: float = 1000.0          # m/s   wave speed, input directly
    N: int = 200               # reaches (N+1 nodes, indices 0..N)
    # --- fluid ---
    rho: float = 998.2         # kg/m^3
    mu: float = 1.002e-3       # Pa s
    # --- friction (PLACEHOLDER, fixed) ---
    f: float = 0.02
    # --- leak (one leak) ---
    leak_enabled: bool = True
    x_leak: float = 400.0      # m  (snapped to nearest node; error reported)
    d_leak: float = 0.005      # m
    Cd_leak: float = 0.62      # PLACEHOLDER, configurable (no source yet; see audit C10)
    H_ext: float = 0.0         # m gauge, external head at the leak
    leak_inflow_allowed: bool = False   # outflow-only by default
    # --- steady state, valve-side parametrization (PLACEHOLDER) ---
    V0: float = 0.3            # m/s  steady velocity just upstream of the valve (Q2 = V0 A)
    H_end: float = 40.0        # m gauge head at the valve (valve discharges to atmosphere)
    # --- valve closure ---
    valve_closure_time: Optional[float] = 0.5   # s, linear; 0.0 = instantaneous; None = no movement
    valve_closure_start: float = 0.0            # s
    # --- run ---
    t_end: float = 15.0        # s
    # --- sensors (PLACEHOLDER positions) ---
    sensors_x: Tuple[float, ...] = (100.0, 300.0, 500.0, 700.0, 900.0)
    # --- validity limits (C6) ---
    vapour_pressure_Pa: float = 2339.0   # PLACEHOLDER ~20 C, order of magnitude only, unverified
    atm_pressure_Pa: float = 101325.0
    mach_flag: float = 1.0e-2            # flag |V|/a above this

    # ---------------- derived ----------------
    @property
    def A(self) -> float:
        return math.pi * self.D ** 2 / 4.0

    @property
    def dx(self) -> float:
        return self.L / self.N

    @property
    def dt(self) -> float:
        return self.dx / self.a

    @property
    def courant(self) -> float:
        return self.a * self.dt / self.dx

    @property
    def B(self) -> float:
        return self.a / (G * self.A)

    @property
    def R(self) -> float:
        return self.f * self.dx / (2.0 * G * self.D * self.A ** 2)

    @property
    def A_leak(self) -> float:
        return math.pi * self.d_leak ** 2 / 4.0

    @property
    def K_L(self) -> float:
        """Orifice constant: Q_L = K_L sgn(h) sqrt|h|, h = H - H_ext."""
        return self.Cd_leak * self.A_leak * math.sqrt(2.0 * G) if self.leak_enabled else 0.0

    @property
    def j_leak(self) -> int:
        return int(round(self.x_leak / self.dx))

    @property
    def x_leak_snapped(self) -> float:
        return self.j_leak * self.dx

    @property
    def Q2(self) -> float:
        return self.V0 * self.A

    @property
    def H_vap(self) -> float:
        return (self.vapour_pressure_Pa - self.atm_pressure_Pa) / (self.rho * G)

    @property
    def Re0(self) -> float:
        return self.rho * self.V0 * self.D / self.mu

    @property
    def x(self):
        import numpy as np
        return np.arange(self.N + 1) * self.dx

    def validate(self) -> None:
        if self.N < 4:
            raise ValueError("N must be >= 4")
        if abs(self.courant - 1.0) > 1e-12:
            raise ValueError("Courant number must be exactly 1")
        if self.leak_enabled and not (1 <= self.j_leak <= self.N - 1):
            raise ValueError("leak must sit at an interior node (1..N-1)")
        if self.H_end <= self.H_ext:
            raise ValueError("H_end must exceed H_ext for outflow through the valve")

    def replace(self, **kw) -> "HydraulicParameters":
        return replace(self, **kw)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["sensors_x"] = list(self.sensors_x)
        return d


# Status labels used in simulation_parameters.csv
PARAM_STATUS = {
    "L": "placeholder", "D": "placeholder", "a": "placeholder", "N": "placeholder",
    "rho": "specified", "mu": "specified", "f": "placeholder (fixed)",
    "leak_enabled": "setting", "x_leak": "placeholder", "d_leak": "specified",
    "Cd_leak": "placeholder (no source)", "H_ext": "setting", "leak_inflow_allowed": "setting",
    "V0": "placeholder", "H_end": "placeholder", "valve_closure_time": "configurable",
    "valve_closure_start": "configurable", "t_end": "configurable", "sensors_x": "placeholder",
    "vapour_pressure_Pa": "placeholder (unverified)", "atm_pressure_Pa": "standard",
    "mach_flag": "setting",
}
