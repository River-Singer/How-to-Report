#!/usr/bin/env python3
"""AKR-04 Knowledge Utility Attribution, 5-Arm Hybrid Context-Aware MF & Active Ablation Lab.

Offline mathematical lab (requires numpy; NEVER imported by local stdlib HTR runtime CLI).
Implements the exact AKR-04 framework documented in `20261210-math-akr-reporting/04`:
  1. Controlled ablation attribution estimators:
     - Standalone SC_i, Leave-One-Out LOO_i, Conditional Marginal MC_i(S0)
     - Exact / Monte Carlo Shapley phi_i, Beta Shapley psi_i^{Beta}
     - Exact 2nd-order Shapley Interaction Index I_{ij}^{SII} vs empty-set pairwise I_{jk}
     - Replacement Gap RG_i(T)
  2. 5-Arm Utility Matrix Completion Benchmark (chat-with-gpt.md L59808-59818):
     - Arm A: Global Mean baseline
     - Arm B: Task + Knowledge Bias baseline
     - Arm C: Biased MF
     - Arm D: Hybrid Context-Aware MF (P_i = A x_i + E_i, Q_j = Q_{parent(j)} + B z_j + delta_j,
              clipped IPS w_{ij} = min(w_max, 1/pi_{ij}), Huber robust loss rho_delta,
              and B-resample Bootstrap uncertainty (U_hat, sigma_hat))
     - Arm E: 2nd-Order Factorization Machines (FM)
     Evaluated separately on Warm-Pair Held-Out AND Cold-Start Unseen Task/Knowledge Held-Out!
  3. Offline Active Ablation Planner:
     - Expected Value of Information per Cost: A(e) = EVI(e) / C(e)
     - Paired sample-size power estimator: n = ceil(((z_{1-alpha/2} + z_{1-beta}) * sigma_d / delta)^2)
"""
from __future__ import annotations

import argparse
from itertools import combinations
import json
import math
from pathlib import Path
import sys
from typing import Any, Callable

import numpy as np


# ---------------------------------------------------------------------------
# 1. AKR-04 Attribution Suite (SC, LOO, MC, Shapley, SII vs I_jk, Beta, RG)
# ---------------------------------------------------------------------------

def _beta_weight(s: int, n: int, alpha: float, beta: float) -> float:
    """Beta-Shapley coalition weight w_{alpha,beta}(|S|) normalized across sizes 0..n-1."""
    # Exact Beta function ratio B(s + beta, n - s - 1 + alpha) / B(alpha, beta) via lgamma
    log_num = math.lgamma(s + beta) + math.lgamma(n - s - 1 + alpha) - math.lgamma(n - 1 + alpha + beta)
    log_den = math.lgamma(alpha) + math.lgamma(beta) - math.lgamma(alpha + beta)
    return math.exp(log_num - log_den)


def compute_attributions(
    item_ids: list[str],
    value_fn: Callable[[frozenset[str]], float],
    *,
    baseline_set: frozenset[str] = frozenset(),
    beta_alpha: float = 1.0,
    beta_beta: float = 4.0,
    replacements: dict[str, list[str]] | None = None,
    mc_perms: int = 400,
    seed: int = 42,
) -> dict[str, Any]:
    """Compute SC, LOO, MC, Shapley, Beta-Shapley, exact SII vs empty-set I_jk, and Replacement Gap."""
    n = len(item_ids)
    full = frozenset(item_ids)
    cache: dict[frozenset[str], float] = {}

    def v(s: frozenset[str]) -> float:
        if s not in cache:
            cache[s] = float(value_fn(s))
        return cache[s]

    v_empty = v(frozenset())
    v_full = v(full)
    v_base = v(baseline_set)

    sc = {i: round(v(frozenset([i])) - v_empty, 6) for i in item_ids}
    loo = {i: round(v_full - v(full - frozenset([i])), 6) for i in item_ids}
    mc = {
        i: round(v(baseline_set | frozenset([i])) - v_base, 6)
        for i in item_ids
    }

    shapley: dict[str, float] = {i: 0.0 for i in item_ids}
    beta_shapley: dict[str, float] = {i: 0.0 for i in item_ids}
    sii_full: dict[str, float] = {}
    empty_pair: dict[str, float] = {}

    if n <= 10:
        exact_mode = True
        fact = [math.factorial(k) for k in range(n + 1)]
        # Precompute Beta size weights normalized so sum_{s=0}^{n-1} C(n-1,s) * w_s = 1
        raw_bw = [_beta_weight(s, n, beta_alpha, beta_beta) for s in range(n)]
        norm_bw = sum(math.comb(n - 1, s) * raw_bw[s] for s in range(n))
        bw = [w / max(1e-12, norm_bw) for w in raw_bw]

        for i in item_ids:
            others = [x for x in item_ids if x != i]
            phi_i = 0.0
            bphi_i = 0.0
            for s_size in range(n):
                w_sh = (fact[s_size] * fact[n - s_size - 1]) / fact[n]
                w_b = bw[s_size]
                for sub in combinations(others, s_size):
                    sf = frozenset(sub)
                    delta = v(sf | frozenset([i])) - v(sf)
                    phi_i += w_sh * delta
                    bphi_i += w_b * delta
            shapley[i] = round(phi_i, 6)
            beta_shapley[i] = round(bphi_i, 6)

        # Exact 2nd-order Shapley Interaction Index vs Empty-Set Pairwise Interaction
        for i, j in combinations(item_ids, 2):
            key = f"{i}__{j}"
            empty_pair[key] = round(
                v(frozenset([i, j])) - v(frozenset([i])) - v(frozenset([j])) + v_empty, 6
            )
            others = [x for x in item_ids if x not in (i, j)]
            sii_val = 0.0
            for s_size in range(n - 1):
                w_sii = 1.0 / ((n - 1) * math.comb(n - 2, s_size))
                for sub in combinations(others, s_size):
                    sf = frozenset(sub)
                    d2 = (
                        v(sf | frozenset([i, j]))
                        - v(sf | frozenset([i]))
                        - v(sf | frozenset([j]))
                        + v(sf)
                    )
                    sii_val += w_sii * d2
            sii_full[key] = round(sii_val, 6)
    else:
        exact_mode = False
        rng = np.random.default_rng(seed)
        # Precompute exact normalized Beta coalition-size weights so Beta-Shapley is genuinely
        # importance-weighted (distinct from uniform Shapley when alpha != beta) & dummy-invariant!
        raw_bw = [_beta_weight(s, n, beta_alpha, beta_beta) for s in range(n)]
        size_masses = [math.comb(n - 1, s) * raw_bw[s] for s in range(n)]
        norm_mass = sum(size_masses) or 1.0
        imp_weight_by_pos = [n * (m / norm_mass) for m in size_masses]

        acc_sh = {i: 0.0 for i in item_ids}
        acc_beta = {i: 0.0 for i in item_ids}
        for _ in range(mc_perms):
            perm = list(rng.permutation(item_ids))
            cur = frozenset()
            v_cur = v(cur)
            for pos, item in enumerate(perm):
                nxt = cur | frozenset([item])
                v_nxt = v(nxt)
                delta = v_nxt - v_cur
                acc_sh[item] += delta
                acc_beta[item] += imp_weight_by_pos[pos] * delta
                cur, v_cur = nxt, v_nxt
        for i in item_ids:
            shapley[i] = round(acc_sh[i] / mc_perms, 6)
            beta_shapley[i] = round(acc_beta[i] / mc_perms, 6)

        # True full-coalition 2nd-order SII via uniform coalition-size Monte Carlo over S subseteq N\{i,j}
        sii_samples = max(64, min(mc_perms, 200))
        for i, j in combinations(item_ids, 2):
            key = f"{i}__{j}"
            empty_pair[key] = round(
                v(frozenset([i, j])) - v(frozenset([i])) - v(frozenset([j])) + v_empty, 6
            )
            others = [x for x in item_ids if x not in (i, j)]
            sii_acc = 0.0
            for _ in range(sii_samples):
                s_sz = int(rng.integers(0, len(others) + 1))
                sub = rng.choice(others, size=s_sz, replace=False).tolist() if s_sz > 0 else []
                sf = frozenset(sub)
                d2 = (
                    v(sf | frozenset([i, j]))
                    - v(sf | frozenset([i]))
                    - v(sf | frozenset([j]))
                    + v(sf)
                )
                sii_acc += d2
            sii_full[key] = round(sii_acc / sii_samples, 6)

    sii_vs_empty_max_diff = (
        round(max(abs(sii_full[k] - empty_pair[k]) for k in sii_full), 6) if sii_full else 0.0
    )

    # Replacement Gap RG_i(T) = Q(N) - max_{r in A_i} Q((N \ {i}) U {r}) (L58670)
    rg: dict[str, float] = {}
    for i, alts in (replacements or {}).items():
        if i in full and alts:
            base_wo = full - frozenset([i])
            best_alt = max(v(base_wo | frozenset([r])) for r in alts)
            rg[i] = round(v_full - best_alt, 6)

    return {
        "exact_mode": exact_mode,
        "v_empty": round(v_empty, 6),
        "v_full": round(v_full, 6),
        "standalone_SC": sc,
        "leave_one_out_LOO": loo,
        "conditional_marginal_MC": mc,
        "shapley_phi": shapley,
        "beta_shapley": beta_shapley,
        "sii_2nd_order": sii_full,
        "empty_set_pairwise_I_jk": empty_pair,
        "sii_vs_empty_max_diff": sii_vs_empty_max_diff,
        "replacement_gap_RG": rg,
    }


# ---------------------------------------------------------------------------
# 2. 5-Arm Utility Matrix Completion Benchmark (A/B/C/D Hybrid MF/E FM)
# ---------------------------------------------------------------------------

def _huber_grad(r: np.ndarray, delta: float = 0.5) -> np.ndarray:
    return np.where(np.abs(r) <= delta, r, delta * np.sign(r))


def _eval_preds(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    err = y_pred - y_true
    rmse = float(np.sqrt(np.mean(err ** 2)))
    mae = float(np.mean(np.abs(err)))
    # Rank correlation (Spearman via rank Pearson)
    if len(y_true) > 2 and np.std(y_true) > 1e-9 and np.std(y_pred) > 1e-9:
        r1 = np.argsort(np.argsort(y_true)).astype(np.float64)
        r2 = np.argsort(np.argsort(y_pred)).astype(np.float64)
        corr = float(np.corrcoef(r1, r2)[0, 1])
    else:
        corr = 0.0
    return {"rmse": round(rmse, 5), "mae": round(mae, 5), "spearman": round(corr, 4)}


class HybridContextMF:
    """AKR-04 Arm D: Hybrid Context-Aware MF with parent hierarchy, clipped IPS & Huber loss."""

    def __init__(
        self,
        n_tasks: int,
        n_items: int,
        n_parents: int,
        dx: int,
        dz: int,
        *,
        k: int = 6,
        l2: float = 0.02,
        huber_delta: float | None = None,
        lr: float = 0.05,
        epochs: int = 180,
        seed: int = 42,
    ):
        self.n_tasks = n_tasks
        self.n_items = n_items
        self.n_parents = n_parents
        self.dx = dx
        self.dz = dz
        self.k = k
        self.l2 = l2
        self.huber_delta = huber_delta
        self.lr = lr
        self.epochs = epochs
        self.seed = seed

        rng = np.random.default_rng(seed)
        self.mu = 0.0
        self.b_t = np.zeros(n_tasks, dtype=np.float64)
        self.b_k = np.zeros(n_items, dtype=np.float64)
        self.w_x = np.zeros(dx, dtype=np.float64)
        self.w_z = np.zeros(dz, dtype=np.float64)
        self.A = rng.normal(0.0, 0.15, size=(dx, k))
        self.B = rng.normal(0.0, 0.15, size=(dz, k))
        self.Q_parent = rng.normal(0.0, 0.10, size=(n_parents, k))
        self.E = np.zeros((n_tasks, k), dtype=np.float64)
        self.delta_k = np.zeros((n_items, k), dtype=np.float64)

    def predict(
        self,
        t_idx: np.ndarray,
        k_idx: np.ndarray,
        X_t: np.ndarray,
        Z_k: np.ndarray,
        parent_of_k: np.ndarray,
    ) -> np.ndarray:
        P = X_t[t_idx] @ self.A + self.E[t_idx]
        Q = self.Q_parent[parent_of_k[k_idx]] + Z_k[k_idx] @ self.B + self.delta_k[k_idx]
        return (
            self.mu
            + self.b_t[t_idx]
            + self.b_k[k_idx]
            + X_t[t_idx] @ self.w_x
            + Z_k[k_idx] @ self.w_z
            + np.sum(P * Q, axis=1)
        )

    def fit(
        self,
        t_idx: np.ndarray,
        k_idx: np.ndarray,
        y: np.ndarray,
        weights: np.ndarray,
        X_t: np.ndarray,
        Z_k: np.ndarray,
        parent_of_k: np.ndarray,
    ) -> "HybridContextMF":
        w_norm = weights / max(1e-8, float(np.mean(weights)))
        self.mu = float(np.average(y, weights=w_norm))
        # Scale-aware Huber threshold resists heavy outliers without stalling gradient steps
        mad = float(np.median(np.abs(y - np.median(y)))) * 1.4826
        delta_eff = float(self.huber_delta) if self.huber_delta is not None else max(0.5, 1.35 * mad)
        n_obs = max(1, len(y))
        p_idx = parent_of_k[k_idx]
        Xt_obs = X_t[t_idx]
        Zk_obs = Z_k[k_idx]

        # Lightweight Adam state for fast, stable convergence across arbitrary utility scales
        params = ["b_t", "b_k", "w_x", "w_z", "A", "B", "E", "delta_k", "Q_parent"]
        m_adam = {nm: np.zeros_like(getattr(self, nm)) for nm in params}
        v_adam = {nm: np.zeros_like(getattr(self, nm)) for nm in params}
        b1, b2, eps = 0.9, 0.999, 1e-8

        for ep in range(1, self.epochs + 1):
            P = Xt_obs @ self.A + self.E[t_idx]
            Q = self.Q_parent[p_idx] + Zk_obs @ self.B + self.delta_k[k_idx]
            pred = self.mu + self.b_t[t_idx] + self.b_k[k_idx] + Xt_obs @ self.w_x + Zk_obs @ self.w_z + np.sum(P * Q, axis=1)
            r = pred - y
            g = (w_norm * _huber_grad(r, delta_eff)) / n_obs

            self.mu -= self.lr * float(np.sum(g))
            grads: dict[str, np.ndarray] = {}
            grads["w_x"] = Xt_obs.T @ g + self.l2 * self.w_x
            grads["w_z"] = Zk_obs.T @ g + self.l2 * self.w_z

            gb_t = np.zeros_like(self.b_t)
            np.add.at(gb_t, t_idx, g)
            grads["b_t"] = gb_t + self.l2 * self.b_t

            gb_k = np.zeros_like(self.b_k)
            np.add.at(gb_k, k_idx, g)
            grads["b_k"] = gb_k + self.l2 * self.b_k

            gQ = g[:, None] * Q
            gP = g[:, None] * P
            grads["A"] = Xt_obs.T @ gQ + self.l2 * self.A
            grads["B"] = Zk_obs.T @ gP + self.l2 * self.B

            gE = np.zeros_like(self.E)
            np.add.at(gE, t_idx, gQ)
            grads["E"] = gE + (2.0 * self.l2) * self.E

            gdK = np.zeros_like(self.delta_k)
            np.add.at(gdK, k_idx, gP)
            grads["delta_k"] = gdK + (2.0 * self.l2) * self.delta_k

            gPar = np.zeros_like(self.Q_parent)
            np.add.at(gPar, p_idx, gP)
            grads["Q_parent"] = gPar + self.l2 * self.Q_parent

            for nm in params:
                gn = grads[nm]
                m_adam[nm] = b1 * m_adam[nm] + (1.0 - b1) * gn
                v_adam[nm] = b2 * v_adam[nm] + (1.0 - b2) * (gn ** 2)
                m_hat = m_adam[nm] / (1.0 - b1 ** ep)
                v_hat = v_adam[nm] / (1.0 - b2 ** ep)
                setattr(self, nm, getattr(self, nm) - self.lr * m_hat / (np.sqrt(v_hat) + eps))
        return self


def _fit_arm_b_bias(n_t: int, n_k: int, t_tr: np.ndarray, k_tr: np.ndarray, y_tr: np.ndarray, l2: float = 0.2) -> tuple[float, np.ndarray, np.ndarray]:
    mu = float(np.mean(y_tr))
    bt = np.zeros(n_t, dtype=np.float64)
    bk = np.zeros(n_k, dtype=np.float64)
    for _ in range(25):
        res_t = y_tr - mu - bk[k_tr]
        sums_t = np.zeros(n_t)
        cnts_t = np.zeros(n_t)
        np.add.at(sums_t, t_tr, res_t)
        np.add.at(cnts_t, t_tr, 1.0)
        bt = sums_t / (cnts_t + l2)

        res_k = y_tr - mu - bt[t_tr]
        sums_k = np.zeros(n_k)
        cnts_k = np.zeros(n_k)
        np.add.at(sums_k, k_tr, res_k)
        np.add.at(cnts_k, k_tr, 1.0)
        bk = sums_k / (cnts_k + l2)
    return mu, bt, bk


def _fit_arm_c_biased_mf(n_t: int, n_k: int, t_tr: np.ndarray, k_tr: np.ndarray, y_tr: np.ndarray, k_dim: int = 6, l2: float = 0.08, seed: int = 42) -> tuple[float, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    mu = float(np.mean(y_tr))
    bt = np.zeros(n_t)
    bk = np.zeros(n_k)
    P = rng.normal(0.0, 0.12, size=(n_t, k_dim))
    Q = rng.normal(0.0, 0.12, size=(n_k, k_dim))
    n_obs = max(1, len(y_tr))
    for ep in range(100):
        lr = 0.08 / (1.0 + 0.015 * ep)
        pred = mu + bt[t_tr] + bk[k_tr] + np.sum(P[t_tr] * Q[k_tr], axis=1)
        g = (pred - y_tr) / n_obs
        mu -= lr * float(np.sum(g))
        gbt = np.zeros(n_t)
        np.add.at(gbt, t_tr, g)
        bt -= lr * (gbt + l2 * bt)
        gbk = np.zeros(n_k)
        np.add.at(gbk, k_tr, g)
        bk -= lr * (gbk + l2 * bk)
        gP = np.zeros_like(P)
        np.add.at(gP, t_tr, g[:, None] * Q[k_tr])
        gQ = np.zeros_like(Q)
        np.add.at(gQ, k_tr, g[:, None] * P[t_tr])
        P -= lr * (gP + l2 * P)
        Q -= lr * (gQ + l2 * Q)
    return mu, bt, bk, P, Q


def _fit_arm_e_fm(F_tr: np.ndarray, y_tr: np.ndarray, k_dim: int = 6, l2: float = 0.05, seed: int = 42) -> tuple[float, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    n, d = F_tr.shape
    w0 = float(np.mean(y_tr))
    w = np.zeros(d, dtype=np.float64)
    V = rng.normal(0.0, 0.1, size=(d, k_dim))
    for ep in range(100):
        lr = 0.06 / (1.0 + 0.015 * ep)
        xv = F_tr @ V
        x2v2 = (F_tr ** 2) @ (V ** 2)
        inter = 0.5 * np.sum(xv ** 2 - x2v2, axis=1)
        pred = w0 + F_tr @ w + inter
        g = (pred - y_tr) / max(1, n)
        w0 -= lr * float(np.sum(g))
        w -= lr * (F_tr.T @ g + l2 * w)
        # d(inter)/dV_{lf} = x_l * (xv_f - x_l * V_{lf})
        gV = F_tr.T @ (g[:, None] * xv) - ((F_tr ** 2).T @ g)[:, None] * V
        V -= lr * (gV + l2 * V)
    return w0, w, V


def _predict_fm(F: np.ndarray, w0: float, w: np.ndarray, V: np.ndarray) -> np.ndarray:
    xv = F @ V
    x2v2 = (F ** 2) @ (V ** 2)
    return w0 + F @ w + 0.5 * np.sum(xv ** 2 - x2v2, axis=1)


def run_5arm_mf_benchmark(
    *,
    n_tasks: int = 60,
    n_items: int = 80,
    n_parents: int = 8,
    dx: int = 10,
    dz: int = 10,
    obs_rate: float = 0.25,
    n_bootstrap: int = 8,
    seed: int = 42,
) -> dict[str, Any]:
    """Run controlled 5-arm AKR-04 MF benchmark with MNAR selection bias, outliers, and cold-start test."""
    rng = np.random.default_rng(seed)
    X_t = rng.normal(size=(n_tasks, dx))
    Z_k = rng.normal(size=(n_items, dz))
    parent_of_k = np.arange(n_items) % n_parents

    # True low-rank + hierarchical + context-driven utility surface U_true [n_tasks, n_items]
    A_true = rng.normal(0.0, 0.45, size=(dx, 4))
    B_true = rng.normal(0.0, 0.45, size=(dz, 4))
    Qp_true = rng.normal(0.0, 0.35, size=(n_parents, 4))
    bt_true = rng.normal(0.0, 0.25, size=n_tasks)
    bk_true = rng.normal(0.0, 0.25, size=n_items)

    P_true = X_t @ A_true + rng.normal(0.0, 0.12, size=(n_tasks, 4))
    Q_true = Qp_true[parent_of_k] + Z_k @ B_true + rng.normal(0.0, 0.12, size=(n_items, 4))
    U_true = 0.25 + bt_true[:, None] + bk_true[None, :] + P_true @ Q_true.T

    # Reserve 15% cold tasks & 15% cold items NEVER seen in training!
    warm_t_cut = int(0.85 * n_tasks)
    warm_k_cut = int(0.85 * n_items)

    # MNAR propensity pi_{ij}: popular/high-utility cells observed more often
    pi_full = 1.0 / (1.0 + np.exp(-(0.6 * U_true - 1.2)))
    pi_full = np.clip(pi_full * (obs_rate / float(np.mean(pi_full))), 0.05, 0.90)

    t_tr_l, k_tr_l, y_tr_l, w_ips_l = [], [], [], []
    t_warm_l, k_warm_l, y_warm_l = [], [], []
    t_cold_l, k_cold_l, y_cold_l = [], [], []

    for i in range(n_tasks):
        for j in range(n_items):
            is_warm = (i < warm_t_cut) and (j < warm_k_cut)
            if is_warm:
                if rng.random() < pi_full[i, j]:
                    noise = rng.normal(0.0, 0.12)
                    # Inject 4% heavy outliers to stress-test Huber robustness
                    if rng.random() < 0.04:
                        noise += rng.choice([-2.5, 2.5])
                    t_tr_l.append(i)
                    k_tr_l.append(j)
                    y_tr_l.append(U_true[i, j] + noise)
                    w_ips_l.append(min(8.0, 1.0 / float(pi_full[i, j])))
                elif rng.random() < 0.25:
                    t_warm_l.append(i)
                    k_warm_l.append(j)
                    y_warm_l.append(U_true[i, j])
            else:
                if rng.random() < 0.35:
                    t_cold_l.append(i)
                    k_cold_l.append(j)
                    y_cold_l.append(U_true[i, j])

    t_tr, k_tr, y_tr, w_ips_oracle = np.array(t_tr_l), np.array(k_tr_l), np.array(y_tr_l), np.array(w_ips_l)
    t_warm, k_warm, y_warm = np.array(t_warm_l), np.array(k_warm_l), np.array(y_warm_l)
    t_cold, k_cold, y_cold = np.array(t_cold_l), np.array(k_cold_l), np.array(y_cold_l)

    # Estimate deployable propensity pi_hat(i, j) STRICTLY from observable (X_t, Z_k, observed_indicator)
    # on warm cells — ZERO access to ground-truth U_true or oracle pi_full!
    obs_set = {(int(ti), int(ki)) for ti, ki in zip(t_tr_l, k_tr_l)}
    prop_X_rows: list[np.ndarray] = []
    prop_y_rows: list[float] = []
    for i in range(warm_t_cut):
        for j in range(warm_k_cut):
            prop_X_rows.append(np.concatenate(([1.0], X_t[i], Z_k[j])))
            prop_y_rows.append(1.0 if (i, j) in obs_set else 0.0)
    Xp = np.asarray(prop_X_rows, dtype=np.float64)
    yp = np.asarray(prop_y_rows, dtype=np.float64)
    wp = np.zeros(Xp.shape[1], dtype=np.float64)
    for _ in range(25):
        zp = np.clip(Xp @ wp, -20.0, 20.0)
        pp = 1.0 / (1.0 + np.exp(-zp))
        grad_p = (Xp.T @ (pp - yp)) / len(yp) + (2.0 / len(yp)) * wp
        Wp = np.clip(pp * (1.0 - pp), 1e-6, 0.25)
        Hp = (Xp.T * Wp) @ Xp / len(yp) + (2.0 / len(yp)) * np.eye(Xp.shape[1])
        step_p = np.linalg.solve(Hp, grad_p)
        wp -= step_p
        if float(np.linalg.norm(step_p)) < 1e-6:
            break
    Xp_tr = np.hstack([np.ones((len(t_tr), 1)), X_t[t_tr], Z_k[k_tr]])
    pi_hat_tr = np.clip(1.0 / (1.0 + np.exp(-np.clip(Xp_tr @ wp, -20.0, 20.0))), 0.05, 0.90)
    w_ips_estimated = np.minimum(8.0, 1.0 / pi_hat_tr)

    # Arm A: Global Mean
    mu_a = float(np.mean(y_tr))
    arm_a_warm = _eval_preds(y_warm, np.full_like(y_warm, mu_a))
    arm_a_cold = _eval_preds(y_cold, np.full_like(y_cold, mu_a))

    # Arm B: Task + Knowledge Bias
    mu_b, bt_b, bk_b = _fit_arm_b_bias(n_tasks, n_items, t_tr, k_tr, y_tr)
    arm_b_warm = _eval_preds(y_warm, mu_b + bt_b[t_warm] + bk_b[k_warm])
    arm_b_cold = _eval_preds(y_cold, mu_b + bt_b[t_cold] + bk_b[k_cold])

    # Arm C: Biased MF
    mu_c, bt_c, bk_c, P_c, Q_c = _fit_arm_c_biased_mf(n_tasks, n_items, t_tr, k_tr, y_tr, seed=seed)
    arm_c_warm = _eval_preds(y_warm, mu_c + bt_c[t_warm] + bk_c[k_warm] + np.sum(P_c[t_warm] * Q_c[k_warm], axis=1))
    arm_c_cold = _eval_preds(y_cold, mu_c + bt_c[t_cold] + bk_c[k_cold] + np.sum(P_c[t_cold] * Q_c[k_cold], axis=1))

    def _fit_arm_d_bootstrap(w_ips_vec: np.ndarray, seed_offset: int) -> tuple[dict[str, float], dict[str, float]]:
        b_rng = np.random.default_rng(seed + seed_offset)
        bw_list, bc_list = [], []
        for b in range(n_bootstrap):
            b_idx = b_rng.integers(0, len(y_tr), size=len(y_tr))
            m_d = HybridContextMF(n_tasks, n_items, n_parents, dx, dz, k=6, seed=seed + seed_offset + b + 1)
            m_d.fit(t_tr[b_idx], k_tr[b_idx], y_tr[b_idx], w_ips_vec[b_idx], X_t, Z_k, parent_of_k)
            bw_list.append(m_d.predict(t_warm, k_warm, X_t, Z_k, parent_of_k))
            bc_list.append(m_d.predict(t_cold, k_cold, X_t, Z_k, parent_of_k))
        bw_m = np.stack(bw_list, axis=0)
        bc_m = np.stack(bc_list, axis=0)
        return (
            {**_eval_preds(y_warm, np.mean(bw_m, axis=0)), "mean_bootstrap_sigma": round(float(np.mean(np.std(bw_m, axis=0, ddof=1))), 4)},
            {**_eval_preds(y_cold, np.mean(bc_m, axis=0)), "mean_bootstrap_sigma": round(float(np.mean(np.std(bc_m, axis=0, ddof=1))), 4)},
        )

    # Arm D (Estimated IPS - realistic deployable) vs Arm D (Oracle IPS - theoretical upper bound)
    arm_d_est_warm, arm_d_est_cold = _fit_arm_d_bootstrap(w_ips_estimated, seed_offset=0)
    arm_d_orc_warm, arm_d_orc_cold = _fit_arm_d_bootstrap(w_ips_oracle, seed_offset=100)

    # Arm E: 2nd-Order Factorization Machine on concatenated [X_t, Z_k]
    F_tr = np.hstack([X_t[t_tr], Z_k[k_tr]])
    F_warm = np.hstack([X_t[t_warm], Z_k[k_warm]])
    F_cold = np.hstack([X_t[t_cold], Z_k[k_cold]])
    w0_e, w_e, V_e = _fit_arm_e_fm(F_tr, y_tr, k_dim=6, seed=seed)
    arm_e_warm = _eval_preds(y_warm, _predict_fm(F_warm, w0_e, w_e, V_e))
    arm_e_cold = _eval_preds(y_cold, _predict_fm(F_cold, w0_e, w_e, V_e))

    return {
        "schema_version": "htr.akr04-5arm-benchmark.v2",
        "propensity_audit": {
            "estimated_ips_uses_oracle_u_true": False,
            "oracle_ips_reported_separately_as_upper_bound": True,
        },
        "counts": {"train_obs": int(len(y_tr)), "warm_test": int(len(y_warm)), "cold_start_test": int(len(y_cold))},
        "warm_heldout": {
            "A_global_mean": arm_a_warm,
            "B_task_item_bias": arm_b_warm,
            "C_biased_mf": arm_c_warm,
            "D_hybrid_context_mf_estimated_ips_huber": arm_d_est_warm,
            "D_hybrid_context_mf_oracle_ips_upper_bound": arm_d_orc_warm,
            "D_hybrid_context_mf_ips_huber": arm_d_est_warm,
            "E_factorization_machine": arm_e_warm,
        },
        "cold_start_heldout": {
            "A_global_mean": arm_a_cold,
            "B_task_item_bias": arm_b_cold,
            "C_biased_mf": arm_c_cold,
            "D_hybrid_context_mf_estimated_ips_huber": arm_d_est_cold,
            "D_hybrid_context_mf_oracle_ips_upper_bound": arm_d_orc_cold,
            "D_hybrid_context_mf_ips_huber": arm_d_est_cold,
            "E_factorization_machine": arm_e_cold,
        },
        "promotion_gate_passed": bool(
            arm_d_est_cold["rmse"] < min(arm_a_cold["rmse"], arm_b_cold["rmse"], arm_c_cold["rmse"])
            and arm_d_est_warm["rmse"] < arm_b_warm["rmse"]
        ),
    }


# ---------------------------------------------------------------------------
# 3. Offline Active Ablation Planner (EVI / Cost & Paired Power Sample Size)
# ---------------------------------------------------------------------------

def paired_power_sample_size(sigma_d: float, delta: float, *, alpha: float = 0.05, power: float = 0.80) -> int:
    """Normal-approximation paired ablation sample size n = ceil(((z_{1-a/2}+z_{1-b})*sigma/delta)^2)."""
    if sigma_d <= 0 or delta <= 0:
        raise ValueError("sigma_d and delta must be positive")
    # Standard normal quantiles without scipy (accurate for common alpha/power; fallback approximation)
    z_table = {0.05: 1.96, 0.01: 2.576, 0.10: 1.645}
    p_table = {0.80: 0.8416, 0.90: 1.2816, 0.95: 1.6449}
    z_a = z_table.get(round(alpha, 2), 1.96)
    z_b = p_table.get(round(power, 2), 0.8416)
    return int(math.ceil((((z_a + z_b) * sigma_d) / delta) ** 2))


def plan_active_ablations(
    candidates: list[dict[str, Any]],
    *,
    budget_k: int = 3,
    n_mc: int = 200,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Rank candidate ablation experiments by Expected Value of Information per Cost: A(e) = EVI(e) / C(e).

    Each candidate dict: {id, mean_utility, sigma, experiment_cost}
    Decision problem: choose top-budget_k items maximizing sum of utilities.
    """
    if not candidates:
        return []
    rng = np.random.default_rng(seed)
    means = np.array([float(c["mean_utility"]) for c in candidates], dtype=np.float64)
    sigmas = np.array([max(1e-6, float(c["sigma"])) for c in candidates], dtype=np.float64)
    costs = np.array([max(1e-6, float(c.get("experiment_cost", 1.0))) for c in candidates], dtype=np.float64)
    k = min(budget_k, len(candidates))

    base_opt = float(np.sum(np.sort(means)[-k:]))
    ranked: list[dict[str, Any]] = []
    for idx, c in enumerate(candidates):
        # Simulate posterior mean update upon observing candidate idx with sigma[idx]
        draws = rng.normal(means[idx], sigmas[idx], size=n_mc)
        post_opts = []
        for y_draw in draws:
            m_post = means.copy()
            m_post[idx] = y_draw
            post_opts.append(float(np.sum(np.sort(m_post)[-k:])))
        evi = max(0.0, float(np.mean(post_opts)) - base_opt)
        acq = evi / float(costs[idx])
        ranked.append({
            "id": c["id"],
            "mean_utility": round(float(means[idx]), 4),
            "sigma": round(float(sigmas[idx]), 4),
            "experiment_cost": round(float(costs[idx]), 4),
            "evi": round(evi, 5),
            "evi_per_cost": round(acq, 5),
        })
    ranked.sort(key=lambda x: (-x["evi_per_cost"], -x["evi"], x["id"]))
    return ranked


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    bm = sub.add_parser("benchmark-mf", help="Run 5-arm AKR-04 MF benchmark (warm + cold-start)")
    bm.add_argument("--seed", type=int, default=42)
    bm.add_argument("--out", type=Path, default=None)

    pw = sub.add_parser("power-size", help="Compute paired ablation minimum sample size")
    pw.add_argument("--sigma", type=float, required=True)
    pw.add_argument("--delta", type=float, required=True)

    args = p.parse_args(argv)
    if args.cmd == "benchmark-mf":
        res = run_5arm_mf_benchmark(seed=args.seed)
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif args.cmd == "power-size":
        n = paired_power_sample_size(args.sigma, args.delta)
        print(json.dumps({"sigma_d": args.sigma, "delta": args.delta, "min_paired_samples": n}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
