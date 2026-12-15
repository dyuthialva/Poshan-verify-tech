"""Offline synthetic simulation & scenario-wise evaluation.

Preserves the original 5-scenario 10-seed baseline (baseline_results.json),
reruns the updated Layer 1 engine on both the baseline population and an
extended 8-scenario stress population (with sex/WHO checks, compressed spread,
legitimate stable growth, and coarse 0.1 kg device precision).

Ground-truth labels and independent repeat checks never enter ranking.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.analytics.quality_engine import QualityThresholds, evaluate_all_centres  # noqa: E402

RULES = QualityThresholds()
CAPACITY = 20
TARGETED = 15
LIMIT = 0.20
BASELINE_KINDS = ["ordinary", "rounding", "repetition", "bias", "mixed"]
EXTENDED_KINDS = [
    "ordinary",
    "legitimate_stable",
    "coarse_01kg",
    "rounding",
    "repetition",
    "bias",
    "compressed",
    "mixed",
]
EXTENDED_PROBS = [0.45, 0.08, 0.08, 0.08, 0.08, 0.08, 0.075, 0.075]
EXTENDED_PROBLEMS = {"rounding", "repetition", "bias", "compressed", "mixed"}


def population_baseline(seed: int):
    """Exact original 5-scenario 100-centre population generator (no sex column, 0% missingness)."""
    streams = np.random.SeedSequence(seed).spawn(102)
    rng = np.random.default_rng(streams[0])
    labels = rng.choice(BASELINE_KINDS, 100, p=[0.6, 0.1, 0.1, 0.1, 0.1])
    centres = []
    rows = []
    checks = {}
    for i, kind in enumerate(labels):
        g = np.random.default_rng(streams[i + 1])
        centres.append(dict(id=i, centre_code=f"C{i:03}", centre_name=str(i), sector_name="Simulation"))
        age = g.integers(6, 55, (30, 1)) + np.arange(6)
        latent = 6 + 0.18 * age + g.normal(0, 0.8, (30, 1)) + g.normal(0, 0.08, age.shape)
        weights = np.round(latent + g.normal(0, 0.07, age.shape), 2)
        if kind in ("bias", "mixed"):
            weights = np.round(weights + 0.3, 2)
        if kind in ("rounding", "mixed"):
            mask = g.random(age.shape) < 0.65
            weights[mask] = np.round(weights[mask] * 2) / 2
        if kind in ("repetition", "mixed"):
            for t in range(1, 6):
                mask = g.random(30) < 0.48
                weights[mask, t] = weights[mask, t - 1]
        sample = g.choice(30, 8, replace=False)
        repeat = latent[sample, -1] + g.normal(0, 0.05, 8)
        checks[i] = int((abs(weights[sample, -1] - repeat) >= LIMIT).sum())
        for j, t in np.ndindex(age.shape):
            rows.append((i, 30 * i + j, t + 1, int(age[j, t]), float(weights[j, t]), 60 + 0.8 * age[j, t], False))
    observed = pd.DataFrame(
        rows,
        columns="centre_id child_id visit_index age_months weight_kg height_cm is_missing".split(),
    )
    return pd.DataFrame(centres), observed, labels, checks, np.random.default_rng(streams[-1])


def population_extended(seed: int, n_centres: int = 120):
    """Extended 8-scenario stress population with WHO-compatible sex/heights & device-precision variants."""
    streams = np.random.SeedSequence(seed + 1000).spawn(n_centres + 2)
    rng = np.random.default_rng(streams[0])
    labels = rng.choice(EXTENDED_KINDS, n_centres, p=EXTENDED_PROBS)
    centres = []
    rows = []
    checks = {}
    for i, kind in enumerate(labels):
        g = np.random.default_rng(streams[i + 1])
        centres.append(dict(id=i, centre_code=f"E{i:03}", centre_name=str(i), sector_name="Extended"))
        sexes = np.where(g.random(30) < 0.5, "F", "M")
        if kind == "legitimate_stable":
            age0 = g.integers(34, 52, (30, 1))
            t_grid = np.arange(6)
            age = age0 + t_grid
            base_w = 5.4 + 0.19 * age0 - 0.00055 * (age0 ** 2) + np.where(sexes == "M", 0.25, 0.0).reshape(30, 1)
            latent_w = base_w + 0.10 * t_grid + g.normal(0, 0.85, (30, 1)) + g.normal(0, 0.04, age.shape)
        else:
            age0 = g.integers(6, 53, (30, 1))
            age = age0 + np.arange(6)
            sex_w = np.where(sexes == "M", 0.25, 0.0).reshape(30, 1)
            latent_w = 5.4 + 0.19 * age - 0.00055 * (age ** 2) + sex_w + g.normal(0, 0.85, (30, 1)) + g.normal(0, 0.05, age.shape)
        sex_h = np.where(sexes == "M", 0.8, 0.0).reshape(30, 1)
        latent_h = 62.0 + 0.85 * age - 0.0028 * (age ** 2) + sex_h + g.normal(0, 1.6, (30, 1))

        if kind == "coarse_01kg":
            weights = np.round(latent_w + g.normal(0, 0.05, age.shape), 1)
        else:
            weights = np.round(latent_w + g.normal(0, 0.06, age.shape), 2)

        if kind in ("bias", "mixed"):
            weights = np.round(weights + 0.30, 2)
        if kind in ("rounding", "mixed"):
            mask = g.random(age.shape) < 0.65
            weights[mask] = np.round(weights[mask] * 2) / 2
        if kind in ("repetition", "mixed"):
            for t in range(1, 6):
                mask = g.random(30) < 0.48
                weights[mask, t] = weights[mask, t - 1]
        if kind == "compressed":
            weights[:, 2:] = np.round(10.30 + g.uniform(-0.04, 0.04, (30, 4)), 2)

        sample = g.choice(30, 8, replace=False)
        repeat = latent_w[sample, -1] + g.normal(0, 0.05, 8)
        checks[i] = int((abs(weights[sample, -1] - repeat) >= LIMIT).sum())
        for j, t in np.ndindex(age.shape):
            rows.append(
                (i, 30 * i + j, sexes[j], t + 1, int(age[j, t]), float(weights[j, t]), round(float(latent_h[j, t]), 1), False)
            )
    observed = pd.DataFrame(
        rows,
        columns="centre_id child_id sex visit_index age_months weight_kg height_cm is_missing".split(),
    )
    return pd.DataFrame(centres), observed, labels, checks, np.random.default_rng(streams[-1])


def select(centres, observed, rng):
    ranked = evaluate_all_centres(centres, observed, RULES)["centres"]
    ids = [p["centre_id"] for p in ranked]
    flags = {p["centre_id"] for p in ranked if p["independent_warning_count"]}
    draw = list(rng.permutation(ids))
    target = ids[:TARGETED]
    return flags, ranked, {
        "Random": draw[:CAPACITY],
        "Rule-based": ids[:CAPACITY],
        "Combined": target + [i for i in draw if i not in target][: CAPACITY - TARGETED],
    }


def rates(row):
    hits = row["identified"]
    visited = row["visited"]
    problems = row["problems"]
    ordinary = row["population"] - problems
    return dict(
        **row,
        precision=round(hits / visited, 5) if visited else 0.0,
        recall=round(hits / problems, 5) if problems else 0.0,
        false_positive_rate=round((visited - hits) / ordinary, 5) if ordinary else 0.0,
        yield_per_100=round(100 * hits / visited, 2) if visited else 0.0,
        confirmation_yield_per_100=round(100 * row["confirmed_injected"] / visited, 2) if visited else 0.0,
    )


def run_suite(pop_fn, problem_set, kinds, seeds=10):
    runs = []
    scenario_rows = []
    classifier_cm = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for seed in range(seeds):
        centres, observed, labels, checks, rng = pop_fn(seed)
        flags, ranked, plans = select(centres, observed, rng)
        truth = {i for i, k in enumerate(labels) if k in problem_set}
        confirmed = {i for i, n in checks.items() if n >= 2}

        for i, kind in enumerate(labels):
            is_prob = kind in problem_set
            is_flag = i in flags
            if is_prob and is_flag:
                classifier_cm["tp"] += 1
            elif not is_prob and is_flag:
                classifier_cm["fp"] += 1
            elif is_prob and not is_flag:
                classifier_cm["fn"] += 1
            else:
                classifier_cm["tn"] += 1
            scenario_rows.append(
                {
                    "seed": seed,
                    "kind": kind,
                    "is_problem": is_prob,
                    "flagged": is_flag,
                    "confirmed": i in confirmed,
                    "sel_Random": i in plans["Random"],
                    "sel_Rule-based": i in plans["Rule-based"],
                    "sel_Combined": i in plans["Combined"],
                    "in_target15": i in set(plans["Rule-based"][:TARGETED]),
                }
            )

        for method, ids in plans.items():
            selected = set(ids)
            runs.append(
                dict(
                    seed=seed,
                    method=method,
                    **rates(
                        dict(
                            population=len(labels),
                            problems=len(truth),
                            visited=len(ids),
                            flagged=len(flags),
                            flagged_visited=len(selected & flags),
                            identified=len(selected & truth),
                            confirmed=len(selected & confirmed),
                            confirmed_injected=len(selected & confirmed & truth),
                        )
                    ),
                )
            )

    frame = pd.DataFrame(runs)
    pooled = [
        dict(
            method=name,
            **rates(frame.loc[frame.method == name, "population":"confirmed_injected"].sum().to_dict()),
        )
        for name in ["Random", "Rule-based", "Combined"]
    ]
    uncertainty = {}
    for name in ["Random", "Rule-based", "Combined"]:
        sub = frame[frame.method == name]
        uncertainty[name] = {
            "precision_mean": round(float(sub["precision"].mean()), 4),
            "precision_sd": round(float(sub["precision"].std(ddof=1)), 4),
            "precision_min": round(float(sub["precision"].min()), 4),
            "precision_max": round(float(sub["precision"].max()), 4),
            "recall_mean": round(float(sub["recall"].mean()), 4),
            "recall_sd": round(float(sub["recall"].std(ddof=1)), 4),
            "confirmation_yield_mean": round(float(sub["confirmation_yield_per_100"].mean()), 2),
            "confirmation_yield_sd": round(float(sub["confirmation_yield_per_100"].std(ddof=1)), 2),
        }

    sc_df = pd.DataFrame(scenario_rows)
    scenario_breakdown = []
    for kind in kinds:
        sub = sc_df[sc_df["kind"] == kind]
        n = int(len(sub))
        flagged_n = int(sub["flagged"].sum())
        confirmed_all_n = int(sub["confirmed"].sum())
        row = {
            "scenario": kind,
            "is_problem": kind in problem_set,
            "total_centres": n,
            "statistically_flagged": flagged_n,
            "flag_rate_pct": round(100.0 * flagged_n / n, 2) if n else 0.0,
            "confirmed_overall": confirmed_all_n,
        }
        for strat in ["Random", "Rule-based", "Combined"]:
            sel = sub[sub[f"sel_{strat}"]]
            sel_n = int(len(sel))
            conf_n = int(sel["confirmed"].sum())
            row[strat] = {
                "selected": sel_n,
                "confirmed": conf_n,
                "scenario_recall_pct": round(100.0 * sel_n / n, 2) if n else 0.0,
                "confirmation_rate_given_selected_pct": round(100.0 * conf_n / sel_n, 2) if sel_n else 0.0,
                "confirmed_recall_pct": round(100.0 * conf_n / n, 2) if n else 0.0,
            }
        scenario_breakdown.append(row)

    # Specifically track Combined's targeted-15 vs random-5 hits on bias if present
    bias_sub = sc_df[sc_df["kind"] == "bias"]
    comb_bias = bias_sub[bias_sub["sel_Combined"]]
    bias_comparison = {
        "total_bias_centres": int(len(bias_sub)),
        "statistically_flagged": int(bias_sub["flagged"].sum()),
        "random_hits": int(bias_sub["sel_Random"].sum()),
        "rule_based_hits": int(bias_sub["sel_Rule-based"].sum()),
        "rule_based_unflagged_hits": int((bias_sub["sel_Rule-based"] & (~bias_sub["flagged"])).sum()),
        "combined_hits": int(len(comb_bias)),
        "combined_targeted_hits": int((comb_bias["in_target15"]).sum()),
        "combined_random_slot_hits": int((~comb_bias["in_target15"]).sum()),
        "combined_unflagged_hits": int((~comb_bias["flagged"]).sum()),
    }

    return {
        "summary": pooled,
        "runs": runs,
        "uncertainty": uncertainty,
        "classifier_confusion_matrix": classifier_cm,
        "scenario_breakdown": scenario_breakdown,
        "bias_audit_comparison": bias_comparison,
    }


def main():
    out = ROOT / "frontend" / "public" / "simulation"
    out.mkdir(exist_ok=True, parents=True)

    # Load preserved original baseline
    baseline_path = out / "baseline_results.json"
    preserved_baseline = (
        json.loads(baseline_path.read_text(encoding="utf-8"))
        if baseline_path.exists()
        else json.loads((out / "results.json").read_text(encoding="utf-8"))
    )

    updated_baseline = run_suite(
        population_baseline,
        {"rounding", "repetition", "bias", "mixed"},
        BASELINE_KINDS,
        seeds=10,
    )
    extended_suite = run_suite(
        population_extended,
        EXTENDED_PROBLEMS,
        EXTENDED_KINDS,
        seeds=10,
    )

    # Write CSVs for updated baseline and extended scenarios
    pd.DataFrame(updated_baseline["runs"]).to_csv(out / "runs.csv", index=False)
    pd.DataFrame(updated_baseline["summary"]).to_csv(out / "summary.csv", index=False)
    pd.DataFrame(extended_suite["scenario_breakdown"]).to_csv(out / "extended_scenarios.csv", index=False)

    payload = {
        "label": "Synthetic simulation (Preserved Baseline + Updated Scenario-Wise & Extended Benchmark)",
        "thresholds": asdict(RULES),
        "capacity": CAPACITY,
        "targeted": TARGETED,
        "limit": LIMIT,
        # Keep top-level summary/runs backward-compatible for baseline comparisons
        "summary": updated_baseline["summary"],
        "runs": updated_baseline["runs"],
        "preserved_baseline": {
            "label": "Original Preserved Baseline (10 seeds x 100 centres, pre-MAD-floor)",
            "summary": preserved_baseline["summary"],
            "runs": preserved_baseline["runs"],
        },
        "updated_baseline": updated_baseline,
        "extended_8_scenario": extended_suite,
    }
    (out / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("=== UPDATED BASELINE SUMMARY (10 seeds x 100 centres) ===")
    print(pd.DataFrame(updated_baseline["summary"]).to_string(index=False))
    print("\n=== BASELINE SCENARIO BREAKDOWN ===")
    print(pd.DataFrame(updated_baseline["scenario_breakdown"])[["scenario", "total_centres", "statistically_flagged", "flag_rate_pct"]].to_string(index=False))
    print("\n=== EXTENDED 8-SCENARIO SUMMARY (10 seeds x 120 centres) ===")
    print(pd.DataFrame(extended_suite["summary"]).to_string(index=False))
    print("\n=== EXTENDED 8-SCENARIO BREAKDOWN ===")
    print(pd.DataFrame(extended_suite["scenario_breakdown"])[["scenario", "total_centres", "statistically_flagged", "flag_rate_pct"]].to_string(index=False))


if __name__ == "__main__":
    main()
