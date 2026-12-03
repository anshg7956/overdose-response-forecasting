"""Score the published four with both EBM column orders, without rerunning search."""

import json

import pandas as pd

from rerun_historical_pruning import FEATURES, HERE, PANEL, PAPER_FOUR
from rerun_2024_bpr_greedy import evaluate_2024, evaluate_2025


def main() -> None:
    df = pd.read_csv(PANEL, parse_dates=["date"], dtype={"GEOID": str})
    df = df[df.year.le(2025)]
    path = pd.read_csv(HERE / "bpr_greedy_2024_path.csv")
    summary_path = HERE / "bpr_greedy_summary.json"
    summary = json.loads(summary_path.read_text())
    paper_path_order = [f for f in FEATURES if f in PAPER_FOUR]
    assert set(paper_path_order) == set(PAPER_FOUR)
    five = path.loc[path.n_features.eq(5), "features"].iloc[0].split(" | ")
    summary["paper_2024_path_order"] = evaluate_2024(df, paper_path_order)
    summary["paper_2025_path_order"] = evaluate_2025(df, paper_path_order)
    summary["paper_2024_final_model_order"] = summary.pop("paper_2024")
    summary["paper_2025_final_model_order"] = summary.pop("paper_2025")
    summary["five_feature_2025"] = evaluate_2025(df, five)
    summary["best_2024_path_size"] = int(path.loc[path.score.idxmax(), "n_features"])
    summary["paper_path_order"] = paper_path_order
    summary["final_model_order"] = PAPER_FOUR
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
