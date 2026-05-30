from __future__ import annotations

from abc import ABC, abstractmethod
from statistics import mean

from .models import Schedule


class SoftRule(ABC):
    name: str

    @abstractmethod
    def score(self, schedule: Schedule) -> float:
        """Return a penalty. Lower is better."""


class IndividualWaitRule(SoftRule):
    name = "individual"

    def score(self, schedule: Schedule) -> float:
        if not schedule.bus_schedules:
            return 0.0
        return max(bus_schedule.total_wait_min for bus_schedule in schedule.bus_schedules)


class OperatorFairnessRule(SoftRule):
    name = "operator"

    def score(self, schedule: Schedule) -> float:
        waits_by_operator: dict[str, list[int]] = {}
        for bus_schedule in schedule.bus_schedules:
            waits_by_operator.setdefault(bus_schedule.bus.operator, []).append(
                bus_schedule.total_wait_min
            )
        operator_averages = [mean(values) for values in waits_by_operator.values()]
        if len(operator_averages) < 2:
            return 0.0
        return max(operator_averages) - min(operator_averages)


class NetworkDelayRule(SoftRule):
    name = "overall"

    def score(self, schedule: Schedule) -> float:
        return sum(bus_schedule.total_wait_min for bus_schedule in schedule.bus_schedules)
