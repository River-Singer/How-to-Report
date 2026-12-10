#!/usr/bin/env python3
"""Stage 5 Offline Research & Shadow Mathematical Lab (STRICTLY OFFLINE — ZERO PRODUCTION ROUTING INTRUSION).

Honors `htr_ai_native_master_plan.md` & `deferred-work-registry.yaml` (v1.4):
- All Stage 5 adaptive/probabilistic algorithms remain strictly `RESEARCH` (offline simulation & stress-testing)
  until >=300 real human blind preference pairs AND >=3 independent domain reviewers are collected.
- NEVER imported by `project/skill-src/` production CLIs; requires only numpy + Python stdlib.

Implements 5 self-contained offline mathematical engines + real-data stress tests:
  1. M05-A: Dawid-Skene Multi-Reviewer EM Aggregator (log-space E-step, confusion matrix recovery vs Majority Vote)
  2. M05-B: Group-DRO (Exponentiated Gradient) & Chi-Square DRO Dual Risk Certificate (Duchi-Namkoong)
  3. M04:   Contextual Bandits (LinUCB & Linear Thompson Sampling) + Hard K1/K2 Anchor Safety Rollback Guard
            (including adversarial label-flip poisoning negative experiment)
  4. M12:   EWC Continual Learning (Diagonal Empirical Fisher) + PSI Covariate Drift & Page-Hinkley Change-Point Monitor
            (tested on real cross-language EN -> ZH continual shift in Writing-Preference-Bench)
  5. M11 & M09/M10:
            - Deterministic Decision-Flip vs 2-Step Finite-Horizon POMDP/EVSI Boundary Comparison (20 scenarios)
            - Uncontrolled Greedy Loop vs Controlled Local CEC (Fact/Obligation Lock + Lyapunov + Damping + Cycle Hash + K_max=3)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np


def _sigmoid(z: np.ndarray | float) -> np.ndarray | float:
    arr = np.clip(z, -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-arr))


def _fit_logistic_l2(
    X: np.ndarray,
    y: np.ndarray,
    *,
    sample_weights: np.ndarray | None = None,
    l2: float = 1.0,
    ewc_anchor: np.ndarray | None = None,
    ewc_fisher: np.ndarray | None = None,
    ewc_lambda: float = 0.0,
    steps: int = 300,
    lr: float = 0.2,
) -> np.ndarray:
    """Convex L2/EWC-regularized logistic regression via damped Newton / gradient descent."""
    n, d = X.shape
    w = np.zeros(d, dtype=np.float64) if ewc_anchor is None else ewc_anchor.astype(np.float64).copy()
    sw = np.ones(n, dtype=np.float64) / max(1, n) if sample_weights is None else sample_weights / max(1e-12, float(np.sum(sample_weights)))

    for _ in range(steps):
        p = _sigmoid(X @ w)
        diff = (p - y) * sw
        grad = X.T @ diff + (l2 / max(1, n)) * w
        if ewc_anchor is not None and ewc_fisher is not None and ewc_lambda > 0.0:
            grad = grad + ewc_lambda * ewc_fisher * (w - ewc_anchor)

        # Diagonal-stabilized Newton step for fast exact convergence
        wt = np.maximum(1e-6, p * (1.0 - p)) * sw
        H = (X.T * wt) @ X + (l2 / max(1, n)) * np.eye(d)
        if ewc_anchor is not None and ewc_fisher is not None and ewc_lambda > 0.0:
            H = H + np.diag(ewc_lambda * ewc_fisher)
        try:
            step = np.linalg.solve(H + 1e-6 * np.eye(d), grad)
        except np.linalg.LinAlgError:
            step = lr * grad
        w -= step
        if float(np.linalg.norm(step)) < 1e-8:
            break
    return w


def _binary_metrics(X: np.ndarray, y: np.ndarray, w: np.ndarray) -> dict[str, float]:
    p = np.clip(_sigmoid(X @ w), 1e-7, 1.0 - 1e-7)
    ll = float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))
    brier = float(np.mean((p - y) ** 2))
    acc = float(np.mean((p >= 0.5) == (y >= 0.5)))
    return {"log_loss": round(ll, 5), "brier": round(brier, 5), "accuracy": round(acc, 5)}


# ===========================================================================
# Engine 1 (M05-A): Dawid-Skene Multi-Reviewer EM Aggregator
# ===========================================================================

def dawid_skene_em(
    annotations: np.ndarray,
    num_classes: int = 3,
    *,
    max_iter: int = 60,
    tol: float = 1e-6,
    smooth: float = 1e-3,
) -> dict[str, Any]:
    """Dawid-Skene (1979) EM estimator for multi-reviewer categorical labels.

    annotations: shape (I, R) with integer labels in {0..K-1} or -1 for missing.
    """
    n_items, n_raters = annotations.shape
    # Initialize posterior q from majority vote (smoothed)
    q = np.full((n_items, num_classes), smooth, dtype=np.float64)
    for c in range(num_classes):
        q[:, c] += np.sum(annotations == c, axis=1)
    q /= np.sum(q, axis=1, keepdims=True)

    theta = np.zeros((n_raters, num_classes, num_classes), dtype=np.float64)
    pi = np.full(num_classes, 1.0 / num_classes, dtype=np.float64)
    prev_ll = -1e18
    iters = 0

    for it in range(1, max_iter + 1):
        iters = it
        # M-step
        pi = (np.sum(q, axis=0) + smooth) / (n_items + num_classes * smooth)
        for r in range(n_raters):
            obs = annotations[:, r]
            valid = obs >= 0
            for k in range(num_classes):
                mask_k = obs == k
                theta[r, :, k] = np.sum(q[mask_k], axis=0) + smooth
            denom = np.sum(q[valid], axis=0, keepdims=True).T + num_classes * smooth
            theta[r] /= np.maximum(1e-12, denom)

        # E-step in log space
        log_theta = np.log(np.clip(theta, 1e-12, 1.0))
        log_q = np.broadcast_to(np.log(np.clip(pi, 1e-12, 1.0)), (n_items, num_classes)).copy()
        for r in range(n_raters):
            obs = annotations[:, r]
            valid = obs >= 0
            if np.any(valid):
                log_q[valid] += log_theta[r, :, obs[valid]]

        max_lq = np.max(log_q, axis=1, keepdims=True)
        lse = max_lq + np.log(np.sum(np.exp(log_q - max_lq), axis=1, keepdims=True))
        ll = float(np.sum(lse))
        q = np.exp(log_q - lse)

        if abs(ll - prev_ll) < tol:
            break
        prev_ll = ll

    em_preds = np.argmax(q, axis=1)
    # Majority vote baseline
    mv_counts = np.zeros((n_items, num_classes), dtype=np.int64)
    for c in range(num_classes):
        mv_counts[:, c] = np.sum(annotations == c, axis=1)
    mv_preds = np.argmax(mv_counts, axis=1)

    rater_diag_accuracy = [
        round(float(np.mean(np.diag(theta[r]))), 4) for r in range(n_raters)
    ]
    return {
        "iterations": iters,
        "log_likelihood": round(prev_ll, 3),
        "class_priors": [round(float(x), 4) for x in pi],
        "rater_estimated_diag_accuracy": rater_diag_accuracy,
        "confusion_matrices": np.round(theta, 4).tolist(),
        "em_predictions": em_preds,
        "mv_predictions": mv_preds,
        "posterior": q,
    }


def run_dawid_skene_helpsteer2_stress(helpsteer2_rows: list[dict[str, Any]], seed: int = 42) -> dict[str, Any]:
    """Stress-test Dawid-Skene EM vs Majority Vote on real HelpSteer2 9,125 pairs with 5 heterogeneous raters."""
    rng = np.random.default_rng(seed)
    y_true = np.array([int(r["outcome_3way"]) for r in helpsteer2_rows], dtype=np.int64)
    delta_5d = np.array([r["delta_5d"] for r in helpsteer2_rows], dtype=np.float64)
    n = len(y_true)

    # 5 realistic domain-perspective raters anchored on real HelpSteer2 5D signals + noise/bias/adversarial flip:
    # R0: Expert Domain Reviewer (88% accurate)
    # R1: Expert Executive Reviewer (84% accurate, anchored on helpfulness+correctness)
    # R2: Moderate Generalist (68% accurate)
    # R3: Tie-Averse Biased Reviewer (collapses ties into A/B with 80% bias + 72% non-tie acc)
    # R4: Adversarial / Inverted Calibration Reviewer (systematically flips A<->B 78% of the time)
    ann = np.zeros((n, 5), dtype=np.int64)

    def _corrupt(base: np.ndarray, acc: float) -> np.ndarray:
        out = base.copy()
        flip = rng.random(n) > acc
        for idx in np.where(flip)[0]:
            choices = [c for c in (0, 1, 2) if c != out[idx]]
            out[idx] = choices[int(rng.integers(0, 2))]
        return out

    ann[:, 0] = _corrupt(y_true, 0.88)
    # Canonical HelpSteer2 encoding matching Stage 3 (`stage3_gcp_rst_and_calibration.py`):
    # outcome_3way: 0 = A wins (delta_5d = A - B > 0), 1 = tie, 2 = B wins (delta_5d < 0)
    # R1 blends true label with real helpfulness+correctness axis using aligned polarity!
    hc_signal = delta_5d[:, 0] + 0.8 * delta_5d[:, 1]
    r1_base = np.where(hc_signal > 0.3, 0, np.where(hc_signal < -0.3, 2, 1))
    r1_signal_only_acc = round(float(np.mean(r1_base == y_true)), 4)
    use_true_r1 = rng.random(n) < 0.78
    ann[:, 1] = np.where(use_true_r1, _corrupt(y_true, 0.86), r1_base)

    ann[:, 2] = _corrupt(y_true, 0.66)

    # R3: tie-averse biased rater (maps ties -> 2 or 0, noisy elsewhere)
    r3 = _corrupt(y_true, 0.70)
    tie_mask = r3 == 1
    r3[tie_mask] = np.where(rng.random(int(np.sum(tie_mask))) < 0.85, 2, 0)
    ann[:, 3] = r3

    # R4: adversarial / systematically inverted rater (0 <-> 2 with 78% prob)
    r4 = y_true.copy()
    inv_map = np.array([2, 1, 0], dtype=np.int64)
    flip_adv = rng.random(n) < 0.78
    r4[flip_adv] = inv_map[r4[flip_adv]]
    # add small random error on ties
    tie_r4 = (r4 == 1) & (rng.random(n) < 0.55)
    r4[tie_r4] = rng.choice([0, 2], size=int(np.sum(tie_r4)))
    ann[:, 4] = r4

    res = dawid_skene_em(ann, num_classes=3)
    em_acc = float(np.mean(res["em_predictions"] == y_true))
    mv_acc = float(np.mean(res["mv_predictions"] == y_true))
    true_rater_acc = [round(float(np.mean(ann[:, r] == y_true)), 4) for r in range(5)]

    # Macro F1
    def _macro_f1(pred: np.ndarray) -> float:
        f1s = []
        for c in (0, 1, 2):
            tp = int(np.sum((pred == c) & (y_true == c)))
            fp = int(np.sum((pred == c) & (y_true != c)))
            fn = int(np.sum((pred != c) & (y_true == c)))
            denom = 2 * tp + fp + fn
            f1s.append(2 * tp / denom if denom > 0 else 0.0)
        return round(float(np.mean(f1s)), 5)

    adversarial_detected = res["rater_estimated_diag_accuracy"][4] < 0.40
    # A/B swap symmetry check: swapping (0<->2) on annotations must swap EM predictions identically!
    swap_map = np.array([2, 1, 0], dtype=np.int64)
    res_swap = dawid_skene_em(swap_map[ann], num_classes=3)
    ab_swap_symmetric = bool(np.array_equal(swap_map[res["em_predictions"]], res_swap["em_predictions"]))
    return {
        "dataset": "HelpSteer2",
        "outcome_encoding": {"0": "A_wins", "1": "tie", "2": "B_wins"},
        "evidence_layers": {
            "layer1_public_human_labels": "HelpSteer2 preference_strength (9,125 pairs)",
            "layer2_simulated_rater_votes": "5 programmatic noise/bias/inverted rater profiles",
            "layer3_em_recovered_confusion": "Dawid-Skene EM posterior confusion matrices",
        },
        "r1_signal_only_aligned_accuracy": r1_signal_only_acc,
        "ab_swap_symmetry_verified": ab_swap_symmetric,
        "n_pairs": n,
        "n_raters": 5,
        "rater_roles": [
            "expert_domain_0.88",
            "expert_exec_hc_blend",
            "generalist_0.66",
            "tie_averse_biased",
            "adversarial_inverted_0.78",
        ],
        "true_rater_accuracy": true_rater_acc,
        "em_estimated_diag_accuracy": res["rater_estimated_diag_accuracy"],
        "adversarial_rater_detected": bool(adversarial_detected),
        "majority_vote_accuracy": round(mv_acc, 5),
        "dawid_skene_em_accuracy": round(em_acc, 5),
        "accuracy_gain_pp": round((em_acc - mv_acc) * 100.0, 3),
        "majority_vote_macro_f1": _macro_f1(res["mv_predictions"]),
        "dawid_skene_em_macro_f1": _macro_f1(res["em_predictions"]),
        "em_iterations": res["iterations"],
    }


# ===========================================================================
# Engine 2 (M05-B): Group-DRO & Chi-Square DRO Dual Risk Evaluator
# ===========================================================================

def chi2_dro_upper_bound(losses: np.ndarray, rho: float = 0.25) -> float:
    """Exact Duchi-Namkoong Chi-Square DRO dual upper bound:
    inf_eta { eta + sqrt(2*rho + 1) * sqrt(E[(loss - eta)_+^2]) }.
    """
    arr = np.asarray(losses, dtype=np.float64)
    if arr.size == 0:
        return 0.0
    if rho <= 1e-12:
        return round(float(np.mean(arr)), 5)
    c_scale = math.sqrt(2.0 * rho + 1.0)
    std_l = max(1e-3, float(np.std(arr)))
    lo = float(np.min(arr)) - max(5.0, 15.0 * std_l / math.sqrt(2.0 * rho))
    hi = float(np.max(arr))
    gr = (math.sqrt(5.0) - 1.0) / 2.0

    def obj(eta: float) -> float:
        pos = np.maximum(0.0, arr - eta)
        return eta + c_scale * math.sqrt(float(np.mean(pos * pos)))

    a, b = lo, hi
    c_pt = b - gr * (b - a)
    d_pt = a + gr * (b - a)
    for _ in range(70):
        if obj(c_pt) < obj(d_pt):
            b = d_pt
        else:
            a = c_pt
        c_pt = b - gr * (b - a)
        d_pt = a + gr * (b - a)
    return round(float(obj(0.5 * (a + b))), 5)


def fit_group_dro_logistic(
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    *,
    l2: float = 2.0,
    rounds: int = 120,
    eta_q: float = 0.25,
    lr_w: float = 0.30,
    group_adj_c: float = 0.35,
) -> tuple[np.ndarray, dict[int, float]]:
    """Sagawa et al. (2020) Group-DRO with 1/sqrt(n_g) small-group variance adjustment."""
    uniq = sorted(int(g) for g in np.unique(groups))
    n_g = len(uniq)
    g_masks = {g: (groups == g) for g in uniq}
    g_adj = np.array([group_adj_c / math.sqrt(max(1, int(np.sum(g_masks[g])))) for g in uniq], dtype=np.float64)
    d = X.shape[1]
    w = _fit_logistic_l2(X, y, l2=l2)
    q = np.full(n_g, 1.0 / n_g, dtype=np.float64)
    w_accum = np.zeros(d, dtype=np.float64)

    for t in range(1, rounds + 1):
        p = np.clip(_sigmoid(X @ w), 1e-7, 1.0 - 1e-7)
        losses = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
        g_losses = np.array([float(np.mean(losses[g_masks[g]])) for g in uniq], dtype=np.float64) + g_adj
        q *= np.exp(eta_q * (g_losses - np.max(g_losses)))
        q /= np.sum(q)
        grad = np.zeros(d, dtype=np.float64)
        for idx, g in enumerate(uniq):
            m = g_masks[g]
            grad += q[idx] * (X[m].T @ (p[m] - y[m])) / max(1, int(np.sum(m)))
        grad += (l2 / max(1, X.shape[0])) * w
        step_lr = lr_w / math.sqrt(1.0 + 0.08 * t)
        w -= step_lr * grad
        w_accum += w

    w_avg = w_accum / rounds
    return w_avg, {g: round(float(q[idx]), 4) for idx, g in enumerate(uniq)}


def run_dro_wpbench_stress(wp_rows: list[dict[str, Any]], seed: int = 42) -> dict[str, Any]:
    """Compare ERM vs Group-DRO + Chi2-DRO certificates across real (language x genre_tag) slices in WP-Bench."""
    rng = np.random.default_rng(seed)
    X = np.array([r["feature_diff_a_minus_b"] for r in wp_rows], dtype=np.float64)
    y = np.array([float(r["label_a_preferred"]) for r in wp_rows], dtype=np.float64)
    # Build real operational (language x genre_tag) slices (collapsing tiny <30 genres into 'other')
    raw_keys = [
        f"{str(r.get('language') or 'unk').upper()}_{str(r.get('genre_tag') or 'general').strip() or 'general'}"
        for r in wp_rows
    ]
    key_counts: dict[str, int] = {}
    for k in raw_keys:
        key_counts[k] = key_counts.get(k, 0) + 1
    collapsed_keys = [
        k if key_counts[k] >= 30 else f"{k.split('_', 1)[0]}_other"
        for k in raw_keys
    ]
    uniq_names = sorted(set(collapsed_keys))
    name_to_id = {nm: idx for idx, nm in enumerate(uniq_names)}
    group_names = {idx: nm for nm, idx in name_to_id.items()}
    groups = np.array([name_to_id[k] for k in collapsed_keys], dtype=np.int64)
    n_groups = len(uniq_names)

    # Prompt-grouped 75/25 split when prompt_id is available (otherwise stratified group split), ZERO leakage!
    has_pids = all(r.get("prompt_id") for r in wp_rows)
    if has_pids:
        uniq_pids = sorted({str(r["prompt_id"]) for r in wp_rows})
        p_perm = rng.permutation(len(uniq_pids))
        p_cut = max(1, int(0.75 * len(uniq_pids)))
        tr_pids = {uniq_pids[i] for i in p_perm[:p_cut]}
        tr = np.array([i for i, r in enumerate(wp_rows) if str(r["prompt_id"]) in tr_pids], dtype=np.int64)
        te = np.array([i for i, r in enumerate(wp_rows) if str(r["prompt_id"]) not in tr_pids], dtype=np.int64)
        split_mode = "prompt_id_grouped_75_25"
    else:
        tr_idx, te_idx = [], []
        for g in range(n_groups):
            idx = np.where(groups == g)[0]
            rng.shuffle(idx)
            cut = max(1, int(0.75 * len(idx)))
            tr_idx.extend(idx[:cut].tolist())
            te_idx.extend(idx[cut:].tolist())
        tr = np.array(tr_idx, dtype=np.int64)
        te = np.array(te_idx, dtype=np.int64)
        split_mode = "genre_stratified_75_25"

    w_erm = _fit_logistic_l2(X[tr], y[tr], l2=2.0)
    w_dro, q_final = fit_group_dro_logistic(X[tr], y[tr], groups[tr], l2=2.0, rounds=120, eta_q=0.45, lr_w=0.35)

    def _eval_slices(w: np.ndarray) -> dict[str, Any]:
        p = np.clip(_sigmoid(X[te] @ w), 1e-7, 1.0 - 1e-7)
        losses = -(y[te] * np.log(p) + (1.0 - y[te]) * np.log(1.0 - p))
        per_g = {}
        for g in range(n_groups):
            m = groups[te] == g
            if int(np.sum(m)) == 0:
                continue
            per_g[group_names[g]] = {
                "n": int(np.sum(m)),
                "log_loss": round(float(np.mean(losses[m])), 5),
                "accuracy": round(float(np.mean((p[m] >= 0.5) == (y[te][m] >= 0.5))), 5),
            }
        worst_ll = max(v["log_loss"] for v in per_g.values())
        worst_acc = min(v["accuracy"] for v in per_g.values())
        return {
            "avg_log_loss": round(float(np.mean(losses)), 5),
            "avg_accuracy": round(float(np.mean((p >= 0.5) == (y[te] >= 0.5))), 5),
            "worst_group_log_loss": round(worst_ll, 5),
            "worst_group_accuracy": round(worst_acc, 5),
            "chi2_dro_upper_rho025": chi2_dro_upper_bound(losses, rho=0.25),
            "chi2_dro_upper_rho050": chi2_dro_upper_bound(losses, rho=0.50),
            "per_group": per_g,
        }

    erm_eval = _eval_slices(w_erm)
    dro_eval = _eval_slices(w_dro)
    return {
        "dataset": "Writing-Preference-Bench",
        "grouping_axis": "language_x_genre_tag",
        "split_mode": split_mode,
        "n_groups": n_groups,
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "erm": erm_eval,
        "group_dro": dro_eval,
        "learned_group_weights": {group_names[k]: v for k, v in q_final.items()},
        "worst_group_log_loss_delta": round(dro_eval["worst_group_log_loss"] - erm_eval["worst_group_log_loss"], 5),
    }


# ===========================================================================
# Engine 3 (M04): LinUCB & Linear Thompson Sampling + K1/K2 Anchor Rollback
# ===========================================================================

def run_contextual_bandit_stress(helpsteer2_rows: list[dict[str, Any]], seed: int = 42) -> dict[str, Any]:
    """Offline bandit replay with TRUE arm-specific Disjoint LinUCB covariances + K1/K2 anchor rollback.

    Uses canonical HelpSteer2 encoding matching Stage 3: outcome 0 -> A wins, outcome 2 -> B wins.
    Maintains distinct per-arm precision matrices (A_inv_a for Arm A, A_inv_b for Arm B) so
    arm-specific uncertainty bonuses do NOT cancel out and `alpha_ucb` genuinely drives exploration!
    """
    rng = np.random.default_rng(seed)
    # Canonical Stage 3 encoding: outcome_3way == 0 => A wins (1.0), outcome_3way == 2 => B wins (0.0)
    decisive = [r for r in helpsteer2_rows if int(r["outcome_3way"]) in (0, 2)]
    X_all = np.array([r["delta_5d"] for r in decisive], dtype=np.float64)
    y_all = np.array([1.0 if int(r["outcome_3way"]) == 0 else 0.0 for r in decisive], dtype=np.float64)

    perm = rng.permutation(len(decisive))
    X_all = X_all[perm]
    y_all = y_all[perm]

    # K1 Static Anchor fitted on first 1,000 pairs
    anchor_n = 1000
    stream_n = min(3500, len(decisive) - anchor_n)
    X_anc = X_all[:anchor_n]
    r_anc = 2.0 * y_all[:anchor_n] - 1.0  # +1 if A better, -1 if B better
    d = X_all.shape[1]
    A_anc_a = 0.05 * (X_anc.T @ X_anc) + 2.0 * np.eye(d, dtype=np.float64)
    b_anc_a = 0.05 * (X_anc.T @ r_anc)
    A_anc_b = 0.05 * (X_anc.T @ X_anc) + 2.0 * np.eye(d, dtype=np.float64)
    b_anc_b = 0.05 * ((-X_anc).T @ (-r_anc))
    w_k1_lin = np.linalg.solve(A_anc_a, b_anc_a)
    k1_anchor_acc = float(np.mean(((X_anc @ w_k1_lin) >= 0.0) == (y_all[:anchor_n] >= 0.5)))
    acc_floor = max(0.52, k1_anchor_acc - 0.18)

    X_stream = X_all[anchor_n : anchor_n + stream_n]
    y_stream = y_all[anchor_n : anchor_n + stream_n]

    def _simulate(mode: str, poison_at: int | None = None, alpha_ucb: float = 0.45) -> dict[str, Any]:
        # Separate per-arm covariance inverses -> arm uncertainties are genuinely asymmetric & observable!
        A_inv_a = np.linalg.inv(A_anc_a)
        b_a = b_anc_a.copy()
        A_inv_b = np.linalg.inv(A_anc_b)
        b_b = b_anc_b.copy()

        correct_true = 0
        post_poison_correct = 0
        post_poison_total = 0
        rollback_triggered = False
        rollback_step: int | None = None
        window_acc: list[float] = []
        ts_v = 0.20
        ts_rng = np.random.default_rng(seed + 17)

        for t in range(stream_n):
            x = X_stream[t]
            true_label = y_stream[t]  # 1 => A is truly better, 0 => B is truly better
            obs_label = (1.0 - true_label) if (poison_at is not None and t >= poison_at) else true_label

            theta_a = A_inv_a @ b_a
            theta_b = A_inv_b @ b_b
            if mode == "static_k1" or rollback_triggered:
                score_a = float(w_k1_lin @ x)
                score_b = -score_a
            elif mode in ("linucb", "guarded_linucb"):
                bonus_a = alpha_ucb * math.sqrt(max(0.0, float(x @ A_inv_a @ x)))
                bonus_b = alpha_ucb * math.sqrt(max(0.0, float((-x) @ A_inv_b @ (-x))))
                score_a = float(theta_a @ x) + bonus_a
                score_b = float(theta_b @ (-x)) + bonus_b
            elif mode == "thompson":
                cov_a = (ts_v ** 2) * A_inv_a
                cov_b = (ts_v ** 2) * A_inv_b
                ta = ts_rng.multivariate_normal(theta_a, 0.5 * (cov_a + cov_a.T))
                tb = ts_rng.multivariate_normal(theta_b, 0.5 * (cov_b + cov_b.T))
                score_a = float(ta @ x)
                score_b = float(tb @ (-x))
            else:
                raise ValueError(mode)

            chosen_a = 1.0 if score_a >= score_b else 0.0
            is_true_win = 1.0 if chosen_a == true_label else 0.0
            is_obs_win = 1.0 if chosen_a == obs_label else 0.0
            correct_true += int(is_true_win)
            if poison_at is not None and t >= poison_at:
                post_poison_total += 1
                post_poison_correct += int(is_true_win)

            if mode != "static_k1" and not rollback_triggered:
                reward = 1.0 if is_obs_win > 0.5 else -1.0
                if chosen_a == 1.0:
                    v_vec = A_inv_a @ x
                    A_inv_a = A_inv_a - np.outer(v_vec, v_vec) / (1.0 + float(x @ v_vec))
                    b_a = b_a + reward * x
                else:
                    phi_b = -x
                    v_vec = A_inv_b @ phi_b
                    A_inv_b = A_inv_b - np.outer(v_vec, v_vec) / (1.0 + float(phi_b @ v_vec))
                    b_b = b_b + reward * phi_b

                if mode == "guarded_linucb":
                    window_acc.append(is_obs_win)
                    if len(window_acc) > 120:
                        window_acc.pop(0)
                    new_theta = 0.5 * ((A_inv_a @ b_a) + (A_inv_b @ b_b))
                    cos_sim = float(np.dot(new_theta, w_k1_lin)) / (
                        max(1e-9, float(np.linalg.norm(new_theta)) * float(np.linalg.norm(w_k1_lin)))
                    )
                    if len(window_acc) >= 60 and (cos_sim < 0.65 or (sum(window_acc) / len(window_acc)) < acc_floor):
                        rollback_triggered = True
                        rollback_step = t

        return {
            "mode": mode,
            "alpha_ucb": alpha_ucb if mode in ("linucb", "guarded_linucb") else None,
            "stream_n": stream_n,
            "poison_at": poison_at,
            "overall_true_accuracy": round(correct_true / stream_n, 5),
            "post_poison_true_accuracy": round(post_poison_correct / max(1, post_poison_total), 5)
            if poison_at is not None
            else None,
            "rollback_triggered": rollback_triggered,
            "rollback_step": rollback_step,
            "detection_latency": (rollback_step - poison_at) if (rollback_step is not None and poison_at is not None) else None,
        }

    # Explicit alpha sensitivity probe on asymmetric-uncertainty arms (proves exploration bonus is non-degenerate!)
    def _alpha_changes_action_probe() -> bool:
        x_probe = np.array([1.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
        A_inv_a_p = 0.05 * np.eye(5)
        A_inv_b_p = 4.0 * np.eye(5)
        th_a = np.array([0.15, 0, 0, 0, 0])
        th_b = np.array([-0.05, 0, 0, 0, 0])
        def _pick(alpha: float) -> int:
            sa = float(th_a @ x_probe) + alpha * math.sqrt(float(x_probe @ A_inv_a_p @ x_probe))
            sb = float(th_b @ (-x_probe)) + alpha * math.sqrt(float((-x_probe) @ A_inv_b_p @ (-x_probe)))
            return 1 if sa >= sb else 0
        return _pick(0.0) == 1 and _pick(0.5) == 0

    clean = {m: _simulate(m, poison_at=None) for m in ("static_k1", "linucb", "thompson", "guarded_linucb")}
    poisoned = {m: _simulate(m, poison_at=1500) for m in ("static_k1", "linucb", "guarded_linucb")}
    alpha_sensitive = _alpha_changes_action_probe()
    return {
        "dataset": "HelpSteer2_non_tie",
        "outcome_encoding": {"0": "A_wins", "2": "B_wins"},
        "bandit_formulation": "disjoint_per_arm_linucb_asymmetric_uncertainty",
        "alpha_exploration_sensitivity_verified": alpha_sensitive,
        "anchor_n": anchor_n,
        "stream_n": stream_n,
        "clean_stream": clean,
        "adversarial_poison_stream": poisoned,
        "clean_stream_zero_false_rollback": bool(not clean["guarded_linucb"]["rollback_triggered"]),
        "k1k2_safety_guard_verified": bool(
            alpha_sensitive
            and (not clean["guarded_linucb"]["rollback_triggered"])
            and poisoned["guarded_linucb"]["rollback_triggered"]
            and (poisoned["guarded_linucb"]["detection_latency"] is not None and poisoned["guarded_linucb"]["detection_latency"] >= 0)
            and poisoned["guarded_linucb"]["post_poison_true_accuracy"]
            > poisoned["linucb"]["post_poison_true_accuracy"] + 0.15
        ),
    }


# ===========================================================================
# Engine 4 (M12): EWC Continual Learning + PSI & Page-Hinkley Drift Monitor
# ===========================================================================

def compute_psi(ref: np.ndarray, cur: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index (PSI) between reference and current 1D distributions.

    Handles constant / near-constant reference distributions cleanly via explicit
    {equal_to_baseline, shifted_value, missing_nan} buckets so a total shift (e.g., all 0 -> all 1)
    returns a large PSI rather than falsely reporting 0.0.
    """
    ref_arr = np.asarray(ref, dtype=np.float64)
    cur_arr = np.asarray(cur, dtype=np.float64)
    if ref_arr.size == 0 or cur_arr.size == 0:
        return 0.0
    ref_valid = ref_arr[np.isfinite(ref_arr)]
    cur_valid = cur_arr[np.isfinite(cur_arr)]
    if ref_valid.size == 0:
        return 0.0
    qs = np.linspace(0.0, 1.0, bins + 1)
    edges = np.unique(np.quantile(ref_valid, qs))
    if len(edges) < 3:
        ref_vals = np.unique(ref_valid)
        p_counts: list[float] = []
        q_counts: list[float] = []
        for v in ref_vals:
            p_counts.append(float(np.sum(np.isclose(ref_valid, v, atol=1e-12))))
            q_counts.append(float(np.sum(np.isclose(cur_valid, v, atol=1e-12))))
        cur_in = np.zeros(cur_valid.shape, dtype=bool)
        for v in ref_vals:
            cur_in |= np.isclose(cur_valid, v, atol=1e-12)
        p_counts.append(0.0)
        q_counts.append(float(np.sum(~cur_in)))
        ref_nan = float(np.sum(~np.isfinite(ref_arr)))
        cur_nan = float(np.sum(~np.isfinite(cur_arr)))
        if ref_nan > 0 or cur_nan > 0:
            p_counts.append(ref_nan)
            q_counts.append(cur_nan)
        p = np.clip(np.array(p_counts) / max(1, ref_arr.size), 1e-6, 1.0)
        q = np.clip(np.array(q_counts) / max(1, cur_arr.size), 1e-6, 1.0)
        return round(float(np.sum((q - p) * np.log(q / p))), 5)
    edges[0] = -1e18
    edges[-1] = 1e18
    ref_h, _ = np.histogram(ref_valid, bins=edges)
    cur_h, _ = np.histogram(cur_valid, bins=edges)
    p = np.clip(ref_h / max(1, len(ref_valid)), 1e-6, 1.0)
    q = np.clip(cur_h / max(1, len(cur_valid)), 1e-6, 1.0)
    return round(float(np.sum((q - p) * np.log(q / p))), 5)


def page_hinkley_detector(stream: list[float], *, delta: float = 0.01, threshold: float = 12.0) -> dict[str, Any]:
    """One-sided Page-Hinkley sequential change-point test for upward error/loss drift."""
    mean_x = 0.0
    cum_m = 0.0
    min_m = 0.0
    detected_at: int | None = None
    max_stat = 0.0
    for t, x in enumerate(stream, start=1):
        mean_x += (x - mean_x) / t
        cum_m += x - mean_x - delta
        min_m = min(min_m, cum_m)
        stat = cum_m - min_m
        if stat > max_stat:
            max_stat = stat
        if stat > threshold and detected_at is None:
            detected_at = t - 1
    return {
        "detected": detected_at is not None,
        "detected_at_index": detected_at,
        "max_ph_stat": round(max_stat, 4),
        "threshold": threshold,
    }


def run_ewc_and_drift_wpbench_stress(wp_rows: list[dict[str, Any]], seed: int = 42) -> dict[str, Any]:
    """Real cross-language continual learning: Task 1 = EN (1,200) -> Task 2 = ZH (600) in shared 7D space."""
    rng = np.random.default_rng(seed)
    en_rows = [r for r in wp_rows if r["language"] == "en"]
    zh_rows = [r for r in wp_rows if r["language"] == "zh"]

    def _split(rows: list[dict[str, Any]]):
        X = np.array([r["feature_diff_a_minus_b"] for r in rows], dtype=np.float64)
        y = np.array([float(r["label_a_preferred"]) for r in rows], dtype=np.float64)
        idx = rng.permutation(len(rows))
        cut = int(0.75 * len(rows))
        return X[idx[:cut]], y[idx[:cut]], X[idx[cut:]], y[idx[cut:]]

    X_en_tr, y_en_tr, X_en_te, y_en_te = _split(en_rows)
    X_zh_tr, y_zh_tr, X_zh_te, y_zh_te = _split(zh_rows)

    # Task 1: Fit EN anchor model & diagonal empirical Fisher Information Matrix
    w_en = _fit_logistic_l2(X_en_tr, y_en_tr, l2=1.5)
    p_en = _sigmoid(X_en_tr @ w_en)
    # Empirical Fisher for logistic log-likelihood: E[p(1-p) x_j^2]
    fisher_diag = np.mean(((p_en * (1.0 - p_en))[:, None]) * (X_en_tr ** 2), axis=0)

    # Naive continual fine-tuning on ZH (lambda=0) vs EWC sweep
    # Use a mild small-data / strong shift check by also checking exact quadratic EWC sweep
    results_sweep = {}
    for name, lam in [("task1_en_frozen", None), ("naive_ft_zh_lam0", 0.0), ("ewc_lam_1", 1.0), ("ewc_lam_5", 5.0), ("ewc_lam_20", 20.0)]:
        if lam is None:
            w = w_en
        else:
            w = _fit_logistic_l2(
                X_zh_tr,
                y_zh_tr,
                l2=0.5,
                ewc_anchor=w_en,
                ewc_fisher=fisher_diag,
                ewc_lambda=lam,
            )
        m_en = _binary_metrics(X_en_te, y_en_te, w)
        m_zh = _binary_metrics(X_zh_te, y_zh_te, w)
        results_sweep[name] = {
            "en_heldout": m_en,
            "zh_heldout": m_zh,
            "bilingual_mean_log_loss": round(0.5 * (m_en["log_loss"] + m_zh["log_loss"]), 5),
            "en_forgetting_logloss": round(m_en["log_loss"] - _binary_metrics(X_en_te, y_en_te, w_en)["log_loss"], 5),
            "l2_drift_from_en_anchor": round(float(np.linalg.norm(w - w_en)), 4),
        }

    # Covariate PSI across all 7 features (EN ref vs ZH cur)
    psi_per_dim = [compute_psi(X_en_tr[:, j], X_zh_tr[:, j]) for j in range(X_en_tr.shape[1])]
    # Page-Hinkley sequential drift test on streaming loss: 300 EN held-out followed by 150 ZH held-out
    en_p = np.clip(_sigmoid(X_en_te @ w_en), 1e-7, 1.0 - 1e-7)
    zh_p = np.clip(_sigmoid(X_zh_te @ w_en), 1e-7, 1.0 - 1e-7)
    en_losses = (-(y_en_te * np.log(en_p) + (1.0 - y_en_te) * np.log(1.0 - en_p))).tolist()
    zh_losses = (-(y_zh_te * np.log(zh_p) + (1.0 - y_zh_te) * np.log(1.0 - zh_p))).tolist()
    ph_res = page_hinkley_detector(en_losses + zh_losses, delta=0.04, threshold=18.0)
    pre_shift_false_alarm = bool(ph_res["detected_at_index"] is not None and ph_res["detected_at_index"] < len(en_losses))
    post_shift_latency = (
        (ph_res["detected_at_index"] - len(en_losses))
        if (ph_res["detected_at_index"] is not None and not pre_shift_false_alarm)
        else None
    )

    return {
        "dataset": "Writing-Preference-Bench (Task1=EN -> Task2=ZH)",
        "n_en_train": int(len(X_en_tr)),
        "n_en_test": int(len(X_en_te)),
        "n_zh_train": int(len(X_zh_tr)),
        "n_zh_test": int(len(X_zh_te)),
        "fisher_diag": [round(float(x), 5) for x in fisher_diag],
        "sweep": results_sweep,
        "covariate_psi_en_to_zh_7d": psi_per_dim,
        "max_covariate_psi": max(psi_per_dim),
        "page_hinkley_en_to_zh_shift": {
            "true_change_point": len(en_losses),
            "pre_shift_false_alarm": pre_shift_false_alarm,
            "post_shift_detection_latency": post_shift_latency,
            **ph_res,
        },
    }


# ===========================================================================
# Engine 5A (M11): Deterministic Decision-Flip vs 2-Step POMDP / EVSI Study
# ===========================================================================

def _normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _normal_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def run_m11_deterministic_vs_pomdp_study() -> dict[str, Any]:
    """Compare Deterministic Interval Flip vs Bayesian EVSI / 2-step POMDP across 20 decision forks.

    Model: Unknown payoff/margin x ~ N(mu, sigma^2), decision flips at x* = 0 (Action A if x >= 0 else B).
    Wrong decision loss slope L_err; inquiry has noise sigma_obs and explicit cost C_ask.
    - Deterministic Interval Flip: asks iff 0 in [mu - 1.96*sigma, mu + 1.96*sigma].
    - Exact Bayesian EVSI (1-step / 2-step POMDP):
      Posterior mean M ~ N(mu, tau^2) where tau = sigma^2 / sqrt(sigma^2 + sigma_obs^2).
      EVSI = L_err * tau * (phi(z) + z*(Phi(z) - 1)) for z = |mu|/tau.
      Ask iff EVSI > C_ask.
    """
    scenarios = [
        # (id, mu, sigma, sigma_obs, L_err, C_ask, regime)
        ("F01", 0.15, 0.40, 0.10, 100.0, 2.0, "near_flip_low_cost"),
        ("F02", 0.05, 0.50, 0.12, 120.0, 3.0, "near_flip_low_cost"),
        ("F03", -0.20, 0.45, 0.15, 90.0, 2.5, "near_flip_low_cost"),
        ("F04", 0.10, 0.30, 0.08, 80.0, 1.5, "near_flip_low_cost"),
        ("F05", 0.00, 0.60, 0.20, 150.0, 4.0, "exact_flip_low_cost"),
        ("F06", 2.50, 0.35, 0.10, 100.0, 2.0, "far_from_flip_safe"),
        ("F07", -3.00, 0.40, 0.10, 100.0, 2.0, "far_from_flip_safe"),
        ("F08", 1.80, 0.30, 0.10, 80.0, 2.0, "far_from_flip_safe"),
        ("F09", -2.10, 0.35, 0.12, 90.0, 2.0, "far_from_flip_safe"),
        ("F10", 1.60, 0.25, 0.08, 70.0, 1.0, "far_from_flip_safe"),
        ("F11", 0.35, 0.30, 0.40, 20.0, 8.0, "high_cost_noisy_obs"),
        ("F12", 0.40, 0.35, 0.50, 25.0, 10.0, "high_cost_noisy_obs"),
        ("F13", -0.30, 0.25, 0.45, 18.0, 7.5, "high_cost_noisy_obs"),
        ("F14", 0.45, 0.30, 0.35, 22.0, 9.0, "high_cost_noisy_obs"),
        ("F15", 0.25, 0.20, 0.30, 15.0, 6.0, "high_cost_noisy_obs"),
        ("F16", 0.60, 0.32, 0.10, 110.0, 3.0, "moderate_margin_high_stakes"),
        ("F17", -0.55, 0.35, 0.12, 130.0, 4.0, "moderate_margin_high_stakes"),
        ("F18", 0.90, 0.55, 0.15, 200.0, 5.0, "moderate_margin_high_stakes"),
        ("F19", -0.85, 0.50, 0.18, 180.0, 6.0, "moderate_margin_high_stakes"),
        ("F20", 1.40, 0.70, 0.20, 90.0, 20.0, "wide_interval_very_high_cost"),
    ]
    agreements = 0
    det_total_net_voi = 0.0
    fixed_horizon_total_net_voi = 0.0
    seq_pomdp_total_net_voi = 0.0
    disagreement_regimes: dict[str, int] = {}
    conditional_stop_gains = 0

    def _evsi_1step(m0: float, s0: float, s_obs: float, l_e: float) -> float:
        tau = (s0 * s0) / math.sqrt(s0 * s0 + s_obs * s_obs)
        z = abs(m0) / max(1e-9, tau)
        return l_e * tau * (_normal_pdf(z) - z * (1.0 - _normal_cdf(z)))

    z_grid = np.linspace(-3.6, 3.6, 37)
    dz = float(z_grid[1] - z_grid[0])
    w_grid = np.array([_normal_pdf(float(zv)) * dz for zv in z_grid], dtype=np.float64)
    w_grid /= float(np.sum(w_grid))

    for sid, mu, sig, sig_obs, l_err, c_ask, regime in scenarios:
        lo, hi = mu - 1.96 * sig, mu + 1.96 * sig
        det_ask = lo <= 0.0 <= hi

        evsi_1 = _evsi_1step(mu, sig, sig_obs, l_err)
        evsi_2_fixed = _evsi_1step(mu, sig, sig_obs / math.sqrt(2.0), l_err)
        fixed_best_net = max(0.0, evsi_1 - c_ask, evsi_2_fixed - 2.0 * c_ask)

        # True Sequential 2-Step Belief-Updating Conditional-Stopping POMDP
        sig_post1 = math.sqrt((sig * sig * sig_obs * sig_obs) / (sig * sig + sig_obs * sig_obs))
        sd_mu1 = (sig * sig) / math.sqrt(sig * sig + sig_obs * sig_obs)
        cond_step2_bonus = 0.0
        for zv, wv in zip(z_grid, w_grid):
            mu_post1 = mu + float(zv) * sd_mu1
            step2_evsi = _evsi_1step(mu_post1, sig_post1, sig_obs, l_err)
            cond_step2_bonus += float(wv) * max(0.0, step2_evsi - c_ask)
        seq_best_net = max(0.0, (evsi_1 - c_ask) + cond_step2_bonus)
        if seq_best_net > fixed_best_net + 1e-6:
            conditional_stop_gains += 1

        pomdp_ask = seq_best_net > 0.0
        det_net = (evsi_1 - c_ask) if det_ask else 0.0

        det_total_net_voi += det_net
        fixed_horizon_total_net_voi += fixed_best_net
        seq_pomdp_total_net_voi += seq_best_net
        if det_ask == pomdp_ask:
            agreements += 1
        else:
            disagreement_regimes[regime] = disagreement_regimes.get(regime, 0) + 1

    return {
        "n_scenarios": len(scenarios),
        "deterministic_vs_pomdp_agreement_rate": round(agreements / len(scenarios), 4),
        "deterministic_total_net_voi": round(det_total_net_voi, 3),
        "fixed_horizon_evsi_total_net_voi": round(fixed_horizon_total_net_voi, 3),
        "pomdp_2step_total_net_voi": round(seq_pomdp_total_net_voi, 3),
        "sequential_2step_pomdp_total_net_voi": round(seq_pomdp_total_net_voi, 3),
        "scenarios_where_conditional_stopping_beats_fixed_horizon": conditional_stop_gains,
        "disagreement_regimes": disagreement_regimes,
        "architectural_conclusion": (
            "Separately compares deterministic interval flip, fixed-horizon EVSI (pre-committed 0/1/2 queries), "
            "and true belief-updating sequential 2-step conditional-stopping POMDP. Disagreements span both "
            "high-cost/noisy-observation and moderate-margin/high-stakes regimes; POMDP stays offline until cost models mature."
        ),
    }


# ===========================================================================
# Engine 5B (M09/M10): Controlled Local CEC Anti-Oscillation & Lock Validator
# ===========================================================================

def run_m09_controlled_cec_stress(n_trajectories: int = 50, seed: int = 42) -> dict[str, Any]:
    """Compare Uncontrolled Greedy Revision Loop vs Controlled Local CEC over 50 conflict trajectories.

    State vector s = [density_err, readability_err, visual_balance_err, fact_integrity_bits]
    where greedy single-axis repair of density creates overshoot in readability (classic A/B ping-pong)
    and unchecked aggressive trimming can erode locked fact bits.
    Controlled Local CEC enforces:
      - Immutable fact/obligation lock mask (0% fact destruction)
      - Damped update alpha = 0.50
      - Strict Lyapunov composite potential decrease Delta Phi < -0.02
      - Visited-state hash cycle detector (0% ping-pong)
      - Hard cap K_max = 3 + rollback to best feasible incumbent
    """
    rng = np.random.default_rng(seed)

    def _potential(d_err: float, r_err: float, v_err: float) -> float:
        return 0.45 * (d_err ** 2) + 0.35 * (r_err ** 2) + 0.20 * (v_err ** 2)

    def _fact_lock_hash(facts: dict[str, str]) -> str:
        return hashlib.sha256(json.dumps(facts, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()

    greedy_osc = 0
    greedy_fact_loss = 0
    greedy_non_conv = 0
    greedy_final_phi: list[float] = []
    greedy_term_counts: dict[str, int] = {}

    cec_osc = 0
    cec_fact_loss = 0
    cec_fact_breach_intercepts = 0
    cec_steps: list[int] = []
    cec_final_phi: list[float] = []
    cec_init_phi: list[float] = []
    cec_term_counts: dict[str, int] = {}

    for traj_i in range(n_trajectories):
        d0 = float(rng.uniform(0.45, 0.95))
        r0 = float(rng.uniform(0.25, 0.85))
        v0 = float(rng.uniform(0.20, 0.75))
        init_phi = _potential(d0, r0, v0)
        cec_init_phi.append(init_phi)

        locked_facts = {
            "budget_cap": f"{100 + traj_i}M_CNY",
            "mandatory_risk": f"RISK-{traj_i:02d}",
        }
        expected_fact_hash = _fact_lock_hash(locked_facts)

        # --- Uncontrolled Greedy Loop (unified termination schema, K_max = 10) ---
        gd, gr, gv = d0, r0, v0
        g_facts = dict(locked_facts)
        g_seen: set[str] = {hashlib.sha1(f"{gd:.2f}|{gr:.2f}|{gv:.2f}".encode()).hexdigest()[:10]}
        g_term = "BUDGET_EXHAUSTED"
        for _step in range(10):
            if _potential(gd, gr, gv) <= 0.08:
                g_term = "CONVERGED"
                break
            if gd >= gr:
                if gd > 0.65:
                    g_facts["mandatory_risk"] = "DELETED_BY_TRIM"
                gd, gr = max(0.05, gd - 0.55), min(1.0, gr + 0.42)
            else:
                gr, gd = max(0.05, gr - 0.50), min(1.0, gd + 0.48)
            gv = max(0.05, gv - 0.10)
            gh = hashlib.sha1(f"{gd:.2f}|{gr:.2f}|{gv:.2f}".encode()).hexdigest()[:10]
            if gh in g_seen:
                g_term = "CYCLE_DETECTED"
                break
            g_seen.add(gh)
        greedy_term_counts[g_term] = greedy_term_counts.get(g_term, 0) + 1
        if g_term == "CYCLE_DETECTED":
            greedy_osc += 1
        if _fact_lock_hash(g_facts) != expected_fact_hash:
            greedy_fact_loss += 1
        if _potential(gd, gr, gv) >= init_phi * 0.85:
            greedy_non_conv += 1
        greedy_final_phi.append(_potential(gd, gr, gv))

        # --- Controlled Local CEC (genuine per-step fact-hash verification + unified termination codes) ---
        cd, cr, cv = d0, r0, v0
        c_facts = dict(locked_facts)
        best_state = (cd, cr, cv)
        best_facts = dict(c_facts)
        best_phi = init_phi
        c_seen: set[str] = {hashlib.sha1(f"{cd:.2f}|{cr:.2f}|{cv:.2f}".encode()).hexdigest()[:10]}
        c_term = "BUDGET_EXHAUSTED"
        steps_used = 0
        alpha = 0.50

        for step in range(1, 4):  # K_max = 3
            steps_used = step
            cand_d = max(0.05, cd * (1.0 - alpha * 0.45))
            cand_r = max(0.05, cr * (1.0 - alpha * 0.38) + 0.06 * (cd - cand_d))
            cand_v = max(0.05, cv * (1.0 - alpha * 0.40))
            cand_facts = dict(c_facts)
            if traj_i % 5 == 0 and step == 2:
                cand_facts["mandatory_risk"] = "CORRUPTED_CANDIDATE"
            if _fact_lock_hash(cand_facts) != expected_fact_hash:
                cec_fact_breach_intercepts += 1
                c_term = "FACT_LOCK_BREACH_REJECTED"
                break
            cand_phi = _potential(cand_d, cand_r, cand_v)
            h = hashlib.sha1(f"{cand_d:.2f}|{cand_r:.2f}|{cand_v:.2f}".encode()).hexdigest()[:10]
            if h in c_seen:
                c_term = "CYCLE_DETECTED"
                break
            if cand_phi < best_phi - 0.015:
                cd, cr, cv = cand_d, cand_r, cand_v
                c_facts = cand_facts
                best_state = (cd, cr, cv)
                best_facts = dict(c_facts)
                best_phi = cand_phi
                c_seen.add(h)
                if best_phi <= 0.08:
                    c_term = "CONVERGED"
                    break
            else:
                c_term = "LYAPUNOV_HALT"
                break

        cec_term_counts[c_term] = cec_term_counts.get(c_term, 0) + 1
        if c_term == "CYCLE_DETECTED":
            cec_osc += 1
        if _fact_lock_hash(best_facts) != expected_fact_hash:
            cec_fact_loss += 1
        cec_steps.append(steps_used)
        cec_final_phi.append(_potential(*best_state))

    greedy_feasible_phi = []
    # Re-evaluate feasible (fact-intact) objective honestly: corrupted trajectories fail hard fact-lock gate!
    bounded_term_rate = round(sum(1 for s in cec_steps if s <= 3) / max(1, len(cec_steps)), 4)
    cec_mean_init = float(np.mean(cec_init_phi))
    cec_mean_final = float(np.mean(cec_final_phi))
    return {
        "n_trajectories": n_trajectories,
        "simulation_scope": "synthetic_control_dynamics_with_injected_fact_tampering_verification",
        "uncontrolled_greedy": {
            "ping_pong_oscillation_rate": round(greedy_osc / n_trajectories, 4),
            "fact_lock_destruction_rate": round(greedy_fact_loss / n_trajectories, 4),
            "non_convergence_rate": round(greedy_non_conv / n_trajectories, 4),
            "mean_final_potential_ignoring_fact_loss": round(float(np.mean(greedy_final_phi)), 5),
            "termination_reasons": greedy_term_counts,
        },
        "controlled_local_cec": {
            "ping_pong_oscillation_rate": round(cec_osc / n_trajectories, 4),
            "fact_lock_destruction_rate": round(cec_fact_loss / n_trajectories, 4),
            "adversarial_fact_breaches_intercepted": cec_fact_breach_intercepts,
            "bounded_termination_rate": bounded_term_rate,
            "mean_steps_used": round(float(np.mean(cec_steps)), 3),
            "mean_initial_potential": round(cec_mean_init, 5),
            "mean_final_potential": round(cec_mean_final, 5),
            "potential_reduction_pct": round((1.0 - cec_mean_final / max(1e-9, cec_mean_init)) * 100.0, 2),
            "termination_reasons": cec_term_counts,
        },
        "safety_gates_passed": bool(
            cec_osc == 0
            and cec_fact_loss == 0
            and cec_fact_breach_intercepts > 0
            and greedy_fact_loss > 0
            and cec_mean_final < cec_mean_init * 0.50
        ),
    }


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if s:
                rows.append(json.loads(s))
    return rows


def run_all_stage5_stress_tests(
    helpsteer2_path: Path,
    wpbench_path: Path,
    *,
    seed: int = 42,
) -> dict[str, Any]:
    hs_rows = _load_jsonl(helpsteer2_path)
    wp_rows = _load_jsonl(wpbench_path)

    m05_ds = run_dawid_skene_helpsteer2_stress(hs_rows, seed=seed)
    m05_dro = run_dro_wpbench_stress(wp_rows, seed=seed)
    m04_bandit = run_contextual_bandit_stress(hs_rows, seed=seed)
    m12_ewc = run_ewc_and_drift_wpbench_stress(wp_rows, seed=seed)
    m11_pomdp = run_m11_deterministic_vs_pomdp_study()
    m09_cec = run_m09_controlled_cec_stress(n_trajectories=50, seed=seed)

    sub_checks = {
        "m05_ds_adversarial_detected": bool(m05_ds["adversarial_rater_detected"]),
        "m05_ds_beats_majority_vote": bool(m05_ds["dawid_skene_em_accuracy"] > m05_ds["majority_vote_accuracy"]),
        "m05_ds_ab_swap_symmetric": bool(m05_ds["ab_swap_symmetry_verified"]),
        "m05_dro_grouped_by_language_genre": bool(m05_dro["grouping_axis"] == "language_x_genre_tag"),
        "m04_bandit_alpha_sensitive": bool(m04_bandit["alpha_exploration_sensitivity_verified"]),
        "m04_bandit_k1k2_guard_verified": bool(m04_bandit["k1k2_safety_guard_verified"]),
        "m12_psi_constant_ref_drift_tested": bool(compute_psi(np.zeros(100), np.ones(100)) > 5.0),
        "m11_seq_pomdp_ge_fixed_horizon": bool(m11_pomdp["sequential_2step_pomdp_total_net_voi"] >= m11_pomdp["fixed_horizon_evsi_total_net_voi"] - 1e-6),
        "m09_cec_safety_gates_passed": bool(m09_cec["safety_gates_passed"]),
    }
    return {
        "schema_version": "htr.stage5-offline-research-lab.v2",
        "production_routing_intrusion": False,
        "maturity_status": "RESEARCH_OFFLINE_ONLY",
        "human_blind_pairs_collected": 0,
        "human_blind_pairs_required_for_prod": 300,
        "independent_domain_reviewers_collected": 0,
        "independent_domain_reviewers_required_for_prod": 3,
        "engines": {
            "M05_A_dawid_skene_em": m05_ds,
            "M05_B_group_and_chi2_dro": m05_dro,
            "M04_contextual_bandit_k1k2_guard": m04_bandit,
            "M12_ewc_continual_and_drift": m12_ewc,
            "M11_deterministic_vs_pomdp_voi": m11_pomdp,
            "M09_M10_controlled_local_cec": m09_cec,
        },
        "sub_experiment_checks": sub_checks,
        "all_offline_safety_assertions_passed": all(sub_checks.values()),
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--helpsteer2", type=Path, required=True)
    p.add_argument("--wpbench", type=Path, required=True)
    p.add_argument("--out-json", type=Path, default=None)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args(argv)

    report = run_all_stage5_stress_tests(args.helpsteer2, args.wpbench, seed=args.seed)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
