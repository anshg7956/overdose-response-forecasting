#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

"$PYTHON_BIN" -m paper_repro.acs_typology
"$PYTHON_BIN" -m paper_repro.demand_typology
"$PYTHON_BIN" -m paper_repro.typology_selection
"$PYTHON_BIN" -m paper_repro.select_poisson
"$PYTHON_BIN" -m paper_repro.forecast
"$PYTHON_BIN" -m paper_repro.uncertainty
"$PYTHON_BIN" -m paper_repro.temporal_validation
"$PYTHON_BIN" -m paper_repro.cell_metrics
"$PYTHON_BIN" -m paper_repro.contextual_audit
"$PYTHON_BIN" -m paper_repro.discordance_figure
"$PYTHON_BIN" -m paper_repro.demand_figure
"$PYTHON_BIN" -m paper_repro.shape_and_audit_figures
"$PYTHON_BIN" scripts/build_paper_assets.py
"$PYTHON_BIN" scripts/verify.py
