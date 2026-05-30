# Architecture

## Scheduler Shape

The scheduler is built around a small constraint-based framework:

- `HardRule.validate(schedule) -> list[str]`
- `SoftRule.score(schedule) -> float`
- `Optimizer.generate_charge_plans(bus)`
- `Optimizer.build_schedule(scenario, plans)`
- `Optimizer.optimize(scenario)`

Hard rules reject invalid schedules. Soft rules assign penalties to valid schedules. This keeps correctness and preference separate, which makes the system easy to extend when the assignment adds new constraints.

## Core Decisions

### Route as Segments

The route is modeled as ordered segments rather than fixed station strings. That lets the same logic work for forward and reverse trips, and it leaves room for real travel times, more stations, multi-charger stations, or skipped stops.

### Plans Before Timelines

For each bus, the optimizer first generates feasible charging plans using battery range and route order. It then simulates station timelines and queues buses onto charger slots. This separation is useful because future rules can either prune plans early or score the final timeline.

### Pluggable Rules

Current hard rules:

- Battery range must not be exceeded.
- A station charger cannot serve overlapping charging events.
- Every charge is exactly 25 minutes.
- Bus events remain in route order.

Current soft rules:

- Individual wait penalty: max wait assigned to any bus.
- Operator fairness penalty: gap between average operator waits.
- Network delay penalty: total wait across all buses.

Adding a new rule means creating a class in `scheduler/hard_rules.py` or `scheduler/soft_rules.py` and registering it in `SchedulerEngine`.

### Scaling Path

For small scenarios, the optimizer evaluates all combinations of feasible plans. If the search space grows beyond `exhaustive_limit`, it switches to a beam-style candidate generator. The public optimizer interface does not change, so a future MILP, OR-Tools CP-SAT, or rolling-horizon optimizer can replace the internal search without changing the Streamlit UI or data contracts.

## Why This Avoids Rewrites

- JSON inputs are stable and scenario-specific.
- Rules are independent classes.
- The optimizer owns search strategy behind one method.
- The UI consumes a `Schedule` object instead of knowing the scheduling algorithm.
- Station charger counts already support more than one charger per station.
