# Bus Charging Scheduler

A Streamlit take-home project for scheduling electric bus charging on the Bengaluru-Kochi corridor.

## What It Does

- Generates feasible charging plans for each bus under a 240 km battery range.
- Enforces hard constraints: route order, one charger per station, 25 minute charge duration, and battery range.
- Optimizes among feasible schedules using tunable weights for individual wait, operator fairness, and overall network delay.
- Shows scenario inputs, per-bus timetables, and per-station charger timelines.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Test

```bash
pytest
```

## Data

Route data lives in `data/route.json`. Scenarios live in `data/scenario*.json`.

The route is represented as ordered segments:

```text
Bengaluru -> A -> B -> C -> D -> Kochi
```

The default feasible charging strategy emerges from the optimizer:

- Forward: charge at `B`, then `D`.
- Reverse: charge at `C`, then `A`.

If congestion makes those stops expensive, the optimizer can choose other feasible station combinations.

## Scoring

```text
total_score =
  individual_weight * max_individual_wait
  + operator_weight * operator_wait_gap
  + overall_weight * total_network_wait
```

Lower scores are better. The scenario JSON controls the weights from one place.
