"""Offline synthetic simulation. Labels and independent measurements never enter ranking."""

from pathlib import Path
import sys, json
from dataclasses import asdict
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.analytics.quality_engine import evaluate_all_centres, QualityThresholds

RULES = QualityThresholds()
CAPACITY = 20
TARGETED = 15
LIMIT = 0.20
KINDS = ["ordinary", "rounding", "repetition", "bias", "mixed"]


def population(seed):
    streams = np.random.SeedSequence(seed).spawn(102)
    rng = np.random.default_rng(streams[0])
    labels = rng.choice(KINDS, 100, p=[0.6, 0.1, 0.1, 0.1, 0.1])
    centres = []
    rows = []
    checks = {}
    for i, kind in enumerate(labels):
        g = np.random.default_rng(streams[i + 1])
        centres.append(
            dict(
                id=i,
                centre_code=f"C{i:03}",
                centre_name=str(i),
                sector_name="Simulation",
            )
        )
        age = g.integers(6, 55, (30, 1)) + np.arange(6)
        latent = (
            6 + 0.18 * age + g.normal(0, 0.8, (30, 1)) + g.normal(0, 0.08, age.shape)
        )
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
            rows.append(
                (
                    i,
                    30 * i + j,
                    t + 1,
                    age[j, t],
                    weights[j, t],
                    60 + 0.8 * age[j, t],
                    False,
                )
            )
    observed = pd.DataFrame(
        rows,
        columns="centre_id child_id visit_index age_months weight_kg height_cm is_missing".split(),
    )
    return (
        pd.DataFrame(centres),
        observed,
        labels,
        checks,
        np.random.default_rng(streams[-1]),
    )


def select(centres, observed, rng):
    ranked = evaluate_all_centres(centres, observed, RULES)["centres"]
    ids = [p["centre_id"] for p in ranked]
    flags = {p["centre_id"] for p in ranked if p["independent_warning_count"]}
    draw = list(rng.permutation(ids))
    target = ids[:TARGETED]
    return flags, {
        "Random": draw[:CAPACITY],
        "Rule-based": ids[:CAPACITY],
        "Combined": target
        + [i for i in draw if i not in target][: CAPACITY - TARGETED],
    }


def rates(row):
    hits = row["identified"]
    return dict(
        **row,
        precision=round(hits / row["visited"], 5),
        recall=round(hits / row["problems"], 5),
        false_positive_rate=round(
            (row["visited"] - hits) / (row["population"] - row["problems"]), 5
        ),
        yield_per_100=round(100 * hits / row["visited"], 2),
    )


def main():
    runs = []
    for seed in range(10):
        centres, observed, labels, checks, rng = population(seed)
        flags, plans = select(centres, observed, rng)
        truth = set(np.flatnonzero(labels != "ordinary"))
        confirmed = {i for i, n in checks.items() if n >= 2}
        for method, ids in plans.items():
            selected = set(ids)
            assert len(selected) == CAPACITY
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
            **rates(
                frame.loc[frame.method == name, "population":"confirmed_injected"]
                .sum()
                .to_dict()
            ),
        )
        for name in plans
    ]
    out = ROOT / "frontend" / "public" / "simulation"
    out.mkdir(exist_ok=True, parents=True)
    frame.to_csv(out / "runs.csv", index=False)
    pd.DataFrame(pooled).to_csv(out / "summary.csv", index=False)
    (out / "results.json").write_text(
        json.dumps(
            dict(
                label="Synthetic simulation",
                thresholds=asdict(RULES),
                capacity=CAPACITY,
                targeted=TARGETED,
                limit=LIMIT,
                summary=pooled,
                runs=runs,
            ),
            indent=2,
        ),
        encoding="utf8",
    )
    print(pd.DataFrame(pooled).to_string(index=False))


if __name__ == "__main__":
    main()
