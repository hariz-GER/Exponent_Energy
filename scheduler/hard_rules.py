from __future__ import annotations

from abc import ABC, abstractmethod

from .models import Schedule


class HardRule(ABC):
    name: str

    @abstractmethod
    def validate(self, schedule: Schedule) -> list[str]:
        """Return validation errors. Empty means the schedule satisfies the rule."""


class BatteryRangeRule(HardRule):
    name = "battery_range"

    def validate(self, schedule: Schedule) -> list[str]:
        return [
            f"{bus_schedule.bus.id}: {violation}"
            for bus_schedule in schedule.bus_schedules
            for violation in bus_schedule.violations
            if "range" in violation.lower()
        ]


class SingleChargerRule(HardRule):
    name = "single_charger"

    def validate(self, schedule: Schedule) -> list[str]:
        errors: list[str] = []
        for station_id, events in schedule.station_timelines.items():
            sorted_events = sorted(events, key=lambda event: event.charge_start_min)
            for prev, current in zip(sorted_events, sorted_events[1:]):
                if current.charge_start_min < prev.charge_end_min:
                    errors.append(
                        f"{station_id}: {current.bus_id} overlaps with {prev.bus_id}"
                    )
        return errors


class ChargingDurationRule(HardRule):
    name = "charging_duration"

    def __init__(self, expected_duration_min: int = 25) -> None:
        self.expected_duration_min = expected_duration_min

    def validate(self, schedule: Schedule) -> list[str]:
        errors = []
        for event in schedule.all_events():
            duration = event.charge_end_min - event.charge_start_min
            if duration != self.expected_duration_min:
                errors.append(
                    f"{event.bus_id} at {event.station_id}: expected "
                    f"{self.expected_duration_min} min, got {duration} min"
                )
        return errors


class RouteOrderRule(HardRule):
    name = "route_order"

    def validate(self, schedule: Schedule) -> list[str]:
        errors = []
        for bus_schedule in schedule.bus_schedules:
            starts = [event.arrival_min for event in bus_schedule.events]
            if starts != sorted(starts):
                errors.append(f"{bus_schedule.bus.id}: charge events are out of route order")
        return errors
