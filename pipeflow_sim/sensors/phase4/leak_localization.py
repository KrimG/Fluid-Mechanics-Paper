"""Joint model fit: x, effective leak area k, per-sensor gain e and offset b (see MATH_DESIGN.md)."""
import numpy as np
from .forward_model import simulate
from .signal_preprocessing import noise_std


def box_fit(spp, sp, spy, sy, syy, n, sigma, e_max, b_max):
    """min over |e|<=e_max, |b|<=b_max of sum((y-(1+e)p-b)^2)/sigma^2 + e^2/se^2 + b^2/sb^2.
    Inputs are sums over samples (any broadcastable shape). Returns (cost, e, b)."""
    w = 1.0 / sigma ** 2
    a11 = spp * w + 3.0 / e_max ** 2            # prior std = bound/sqrt(3)
    a12 = sp * w
    a22 = n * w + 3.0 / b_max ** 2
    g1, g2 = (spy - spp) * w, (sy - sp) * w
    r2 = (syy - 2 * spy + spp) * w

    def cost(e, b):
        return r2 - 2 * (e * g1 + b * g2) + a11 * e * e + 2 * a12 * e * b + a22 * b * b

    det = a11 * a22 - a12 * a12
    e, b = (a22 * g1 - a12 * g2) / det, (a11 * g2 - a12 * g1) / det
    c = cost(e, b)
    outside = (np.abs(e) > e_max) | (np.abs(b) > b_max)
    if np.any(outside):                          # convex problem: the optimum is then on an edge
        best_c, best_e, best_b = np.full(c.shape, np.inf), np.zeros(c.shape), np.zeros(c.shape)
        edges = [(s * e_max, np.clip((g2 - a12 * s * e_max) / a22, -b_max, b_max)) for s in (-1, 1)]
        edges += [(np.clip((g1 - a12 * s * b_max) / a11, -e_max, e_max), s * b_max) for s in (-1, 1)]
        for ee, bb in edges:
            cc = cost(ee, bb)
            m = cc < best_c
            best_c = np.where(m, cc, best_c)
            best_e, best_b = np.where(m, ee, best_e), np.where(m, bb, best_b)
        c, e, b = np.where(outside, best_c, c), np.where(outside, best_e, e), np.where(outside, best_b, b)
    return c, e, b


class Localizer:
    def __init__(self, priors, library, x_sensors, t):
        self.pr, self.lib, self.xs, self.t = priors, library, x_sensors, t
        T = library["T"]
        self.nx, self.nk, self.ns, self.n = T.shape
        self.flat = T.reshape(-1, self.ns, self.n)
        self.spp = np.einsum("msn,msn->ms", self.flat, self.flat)
        self.sp = self.flat.sum(axis=2)
        self.threshold = None

    def _bounds(self):
        s = self.pr["sensor"]
        return s["gain_bound"], s["offset_bound_Pa"]

    def _cost(self, spp, sp, spy, sy, syy, sigma):
        e_max, b_max = self._bounds()
        return box_fit(spp, sp, spy, sy, syy, self.n, sigma, e_max, b_max)[0].sum(axis=-1)

    def _coarse(self, y):
        sigma = noise_std(self.t, y, self.pr["hydraulic"]["valve_closure_start"])
        sy, syy = y.sum(axis=1), (y * y).sum(axis=1)
        spy = np.stack([self.flat[:, s] @ y[s] for s in range(self.ns)], axis=1)
        J = self._cost(self.spp, self.sp, spy, sy, syy, sigma).reshape(self.nx, self.nk)
        T0 = self.lib["T0"]
        J0 = float(self._cost((T0 * T0).sum(1), T0.sum(1), (T0 * y).sum(1), sy, syy, sigma))
        return sigma, sy, syy, spy.reshape(self.nx, self.nk, self.ns), J, J0

    def detection_statistic(self, y):
        *_, J, J0 = self._coarse(y)
        return J0 - float(J.min())

    def estimate(self, y):
        dec = self.pr["decision"]
        sigma, sy, syy, spy, J, J0 = self._coarse(y)
        x, k, T = self.lib["x"], self.lib["k"], self.lib["T"]
        coarse_profile = J.min(axis=1)
        points = {float(xx): (float(J[i].min()), float(k[J[i].argmin()])) for i, xx in enumerate(x)}
        u = np.linspace(0, 1, 11)                    # 0.5 m steps inside a 5 m cell
        W = np.stack([np.outer(1 - u, 1 - u), np.outer(1 - u, u), np.outer(u, 1 - u), np.outer(u, u)], axis=-1)
        near = coarse_profile <= J.min() + 100.0
        for i in range(self.nx - 1):
            if not (near[i] or near[i + 1]):
                continue
            best = np.full(len(u), np.inf)
            bk = np.zeros(len(u))
            for j in range(self.nk - 1):
                nodes = [(i, j), (i, j + 1), (i + 1, j), (i + 1, j + 1)]
                V = np.stack([T[a, b] for a, b in nodes])          # (4, ns, n)
                G = np.einsum("asn,bsn->sab", V, V)
                S = V.sum(axis=2)                                   # (4, ns)
                C = np.stack([spy[a, b] for a, b in nodes])         # (4, ns)
                spp = np.einsum("uva,sab,uvb->uvs", W, G, W, optimize=True)
                cost = self._cost(spp, W @ S, W @ C, sy, syy, sigma)   # (nu_x, nu_k)
                m = cost.argmin(axis=1)
                c = cost[np.arange(len(u)), m]
                upd = c < best
                best = np.where(upd, c, best)
                bk = np.where(upd, k[j] + u[m] * (k[j + 1] - k[j]), bk)
            for q, uq in enumerate(u):
                xx = round(float(x[i] + uq * (x[i + 1] - x[i])), 3)
                if xx not in points or best[q] < points[xx][0]:
                    points[xx] = (float(best[q]), float(bk[q]))
        px = np.array(sorted(points))
        P = np.array([points[v][0] for v in px])
        pk = np.array([points[v][1] for v in px])
        i1 = int(P.argmin())
        J1, x_hat, k_hat = float(P[i1]), float(px[i1]), float(pk[i1])
        lam = J0 - J1

        minima = []
        order = [i for i in range(len(P))
                 if P[i] <= J1 + dec["report_delta"] and P[i] <= P[max(i - 1, 0)] and P[i] <= P[min(i + 1, len(P) - 1)]]
        for i in sorted(order, key=lambda i: P[i]):
            if all(abs(px[i] - m[0]) >= dec["min_separation_m"] for m in minima):
                minima.append((float(px[i]), float(P[i] - J1)))
        inside = px[P <= J1 + dec["ci_delta"]]
        pieces = np.split(inside, np.where(np.diff(inside) > 5.01)[0] + 1)
        ci = [(float(g[0]) - 0.25, float(g[-1]) + 0.25) for g in pieces]   # half a refinement step

        std_x, corr, e_hat, b_hat = self._local(y, sigma, x_hat, k_hat)
        ratio = J1 / (self.ns * self.n)
        ambiguous = len(ci) > 1 or any(dj <= dec["ambiguity_delta"] for _, dj in minima[1:])
        at_bound = (x_hat <= x[0] or x_hat >= x[-1] or k_hat <= k[0] * 1.001 or k_hat >= k[-1] * 0.999)
        detected = self.threshold is not None and lam > self.threshold
        status = ("NO_LEAK" if not detected else "AT_BOUND" if at_bound else
                  "AMBIGUOUS" if ambiguous else "POOR_FIT" if ratio > dec["poor_fit_ratio"] else "LOCALIZED")
        Cd = self.pr["search"]["Cd"]
        return dict(status=status, detected=detected, Lambda=lam, threshold=self.threshold, x_hat_m=x_hat,
                    ci=ci, std_x_local_m=std_x, corr_x_k=corr, k_hat_m2=k_hat,
                    d_hat_mm_at_Cd=float(np.sqrt(4 * k_hat / (np.pi * Cd)) * 1000), sigma_Pa=sigma,
                    fit_ratio=ratio, minima=minima, gain_hat=e_hat, offset_hat_Pa=b_hat,
                    profile=(px, P - J1))

    def _local(self, y, sigma, x_hat, k_hat):
        """Gauss-Newton covariance at the estimate (local only), plus fitted gains and offsets."""
        T, x, k = self.lib["T"], self.lib["x"], self.lib["k"]
        i = int(np.clip(np.searchsorted(x, x_hat, "right") - 1, 0, len(x) - 2))
        j = int(np.clip(np.searchsorted(k, k_hat, "right") - 1, 0, len(k) - 2))
        hx, hk = x[i + 1] - x[i], k[j + 1] - k[j]
        u, v = (x_hat - x[i]) / hx, (k_hat - k[j]) / hk
        a, b, c, d = T[i, j], T[i, j + 1], T[i + 1, j], T[i + 1, j + 1]
        p = (1 - u) * ((1 - v) * a + v * b) + u * ((1 - v) * c + v * d)
        dpx = ((1 - v) * (c - a) + v * (d - b)) / hx
        dpk = ((1 - u) * (b - a) + u * (d - c)) / hk
        e_max, b_max = self._bounds()
        _, e, off = box_fit((p * p).sum(1), p.sum(1), (p * y).sum(1), y.sum(1), (y * y).sum(1),
                            self.n, sigma, e_max, b_max)
        ns, n = self.ns, self.n
        Jm = np.zeros((ns * n, 2 + 2 * ns))
        prior = np.zeros(2 + 2 * ns)
        kref = k[-1]
        for s in range(ns):
            r = slice(s * n, (s + 1) * n)
            Jm[r, 0] = dpx[s]
            Jm[r, 1] = dpk[s] * kref
            Jm[r, 2 + s] = p[s] * e_max
            Jm[r, 2 + ns + s] = b_max
            prior[2 + s] = prior[2 + ns + s] = 3.0
        cov = np.linalg.pinv(Jm.T @ Jm / sigma ** 2 + np.diag(prior))
        std = np.sqrt(np.diag(cov))
        return float(std[0]), float(cov[0, 1] / (std[0] * std[1])), e, off
