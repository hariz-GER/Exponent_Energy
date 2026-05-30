from __future__ import annotations

from pathlib import Path

from .hard_rules import BatteryRangeRule, ChargingDurationRule, RouteOrderRule, SingleChargerRule
from .io import load_route, load_scenario
from .models import Route, Scenario, Schedule
from .optimizer import Optimizer
from .soft_rules import IndividualWaitRule, NetworkDelayRule, OperatorFairnessRule


class SchedulerEngine:
    def __init__(
        self,
        route: Route,
        range_km: int = 240,
        charge_duration_min: int = 25,
    ) -> None:
        self.route = route
        self.optimizer = Optimizer(
            route=route,
            hard_rules=[
                BatteryRangeRule(),
                SingleChargerRule(),
                ChargingDurationRule(charge_duration_min),
                RouteOrderRule(),
            ],
            soft_rules=[
                IndividualWaitRule(),
                OperatorFairnessRule(),
                NetworkDelayRule(),
            ],
            range_km=range_km,
            charge_duration_min=charge_duration_min,
        )

    @classmethod
    def from_files(cls, route_path: str | Path) -> "SchedulerEngine":
        return cls(route=load_route(route_path))

    def load_scenario(self, scenario_path: str | Path) -> Scenario:
        return load_scenario(scenario_path)

    def schedule(self, scenario: Scenario) -> Schedule:
        return self.optimizer.optimize(scenario)
