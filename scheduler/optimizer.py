from __future__ import annotations

from dataclasses import replace
from itertools import product
from math import inf
from typing import Iterable

from .hard_rules import HardRule
from .models import (
    Bus,
    BusSchedule,
    ChargeEvent,
    ChargePlan,
    Route,
    Scenario,
    Schedule,
)
from .soft_rules import SoftRule


class Optimizer:
    def __init__(
        self,
        route: Route,
        hard_rules: Iterable[HardRule],
        soft_rules: Iterable[SoftRule],
        range_km: int = 240,
        charge_duration_min: int = 25,
        beam_width: int = 250,
        exhaustive_limit: int = 25_000,
    ) -> None:
        self.route = route
        self.hard_rules = tuple(hard_rules)
        self.soft_rules = tuple(soft_rules)
        self.range_km = range_km
        self.charge_duration_min = charge_duration_min
        self.beam_width = beam_width
        self.exhaustive_limit = exhaustive_limit

    def optimize(self, scenario: Scenario) -> Schedule:
        plan_options = [self.generate_charge_plans(bus) for bus in scenario.buses]
        if any(not options for options in plan_options):
            missing = [
                scenario.buses[index].id
                for index, options in enumerate(plan_options)
                if not options
            ]
            raise ValueError(f"No feasible charge plan for buses: {', '.join(missing)}")

        total_combinations = 1
        for options in plan_options:
            total_combinations *= len(options)

        if total_combinations <= self.exhaustive_limit:
            candidates = product(*plan_options)
        else:
            candidates = self._beam_candidates(plan_options)

        best_schedule: Schedule | None = None
        best_score = inf
        for plans in candidates:
            schedule = self.build_schedule(scenario, plans)
            errors = self.validate(schedule)
            if errors:
                continue
            scored = self.score(schedule, scenario)
            if scored.score < best_score:
                best_score = scored.score
                best_schedule = scored

        if best_schedule is None:
            raise ValueError("Unable to build a hard-rule-valid schedule")
        return best_schedule

    def generate_charge_plans(self, bus: Bus) -> list[ChargePlan]:
        nodes = self.route.nodes_for_direction(bus.direction)
        plans: set[tuple[str, ...]] = set()

        def walk(index: int, remaining_range: int, charges: tuple[str, ...]) -> None:
            if index == len(nodes) - 1:
                plans.add(charges)
                return

            node = nodes[index]
            next_node = nodes[index + 1]
            segment = self.route.segment_between(node, next_node)
            if segment.distance_km <= remaining_range:
                walk(index + 1, remaining_range - segment.distance_km, charges)

            if node in self.route.stations and (not charges or charges[-1] != node):
                if segment.distance_km <= self.range_km:
                    walk(index + 1, self.range_km - segment.distance_km, (*charges, node))

        walk(index=0, remaining_range=self.range_km, charges=())
        node_order = {node: index for index, node in enumerate(nodes)}
        return [
            ChargePlan(bus_id=bus.id, station_ids=stations)
            for stations in sorted(
                plans,
                key=lambda item: (
                    len(item),
                    tuple(-node_order[station_id] for station_id in item),
                    item,
                ),
            )
        ]

    def build_schedule(
        self,
        scenario: Scenario,
        plans: Iterable[ChargePlan],
    ) -> Schedule:
        plan_by_bus = {plan.bus_id: plan for plan in plans}
        station_next_free: dict[str, list[int]] = {
            station.id: [0] * station.chargers for station in self.route.stations.values()
        }
        station_timelines: dict[str, list[ChargeEvent]] = {
            station_id: [] for station_id in self.route.stations
        }
        bus_schedules: list[BusSchedule] = []

        for bus in sorted(scenario.buses, key=lambda item: item.departure_time):
            plan = plan_by_bus[bus.id]
            bus_schedule = self._simulate_bus(bus, plan, station_next_free, station_timelines)
            bus_schedules.append(bus_schedule)

        return Schedule(
            scenario_name=scenario.scenario_name,
            bus_schedules=bus_schedules,
            score=0.0,
            score_breakdown={},
            weights=scenario.weights,
            station_timelines=station_timelines,
        )

    def validate(self, schedule: Schedule) -> list[str]:
        return [error for rule in self.hard_rules for error in rule.validate(schedule)]

    def score(self, schedule: Schedule, scenario: Scenario) -> Schedule:
        breakdown = {rule.name: rule.score(schedule) for rule in self.soft_rules}
        total = (
            scenario.weights.individual * breakdown.get("individual", 0.0)
            + scenario.weights.operator * breakdown.get("operator", 0.0)
            + scenario.weights.overall * breakdown.get("overall", 0.0)
        )
        return replace(schedule, score=total, score_breakdown=breakdown)

    def _simulate_bus(
        self,
        bus: Bus,
        plan: ChargePlan,
        station_next_free: dict[str, list[int]],
        station_timelines: dict[str, list[ChargeEvent]],
    ) -> BusSchedule:
        nodes = self.route.nodes_for_direction(bus.direction)
        planned_stations = set(plan.station_ids)
        current_time = bus.departure_time
        remaining_range = self.range_km
        events: list[ChargeEvent] = []
        violations: list[str] = []

        for index, node in enumerate(nodes[:-1]):
            if node in planned_stations:
                if node not in self.route.stations:
                    violations.append(f"{node} is not a charging station")
                else:
                    charger_slots = station_next_free[node]
                    slot_index = min(range(len(charger_slots)), key=charger_slots.__getitem__)
                    charge_start = max(current_time, charger_slots[slot_index])
                    charge_end = charge_start + self.charge_duration_min
                    event = ChargeEvent(
                        bus_id=bus.id,
                        operator=bus.operator,
                        station_id=node,
                        arrival_min=current_time,
                        wait_min=charge_start - current_time,
                        charge_start_min=charge_start,
                        charge_end_min=charge_end,
                    )
                    events.append(event)
                    station_timelines[node].append(event)
                    charger_slots[slot_index] = charge_end
                    current_time = charge_end
                    remaining_range = self.range_km

            next_node = nodes[index + 1]
            segment = self.route.segment_between(node, next_node)
            if segment.distance_km > remaining_range:
                violations.append(
                    f"range exceeded before {node}->{next_node}: "
                    f"{segment.distance_km} km with {remaining_range} km remaining"
                )
            remaining_range -= segment.distance_km
            current_time += segment.duration_min

        baseline = self._baseline_travel_time(bus)
        return BusSchedule(
            bus=bus,
            plan=plan,
            events=events,
            final_arrival_min=current_time,
            route_delay_min=current_time - baseline,
            feasible=not violations,
            violations=violations,
        )

    def _baseline_travel_time(self, bus: Bus) -> int:
        nodes = self.route.nodes_for_direction(bus.direction)
        return bus.departure_time + sum(
            self.route.segment_between(nodes[index], nodes[index + 1]).duration_min
            for index in range(len(nodes) - 1)
        ) + self.charge_duration_min * len(self.generate_charge_plans(bus)[0].station_ids)

    def _beam_candidates(self, plan_options: list[list[ChargePlan]]):
        partials: list[tuple[ChargePlan, ...]] = [()]
        for options in plan_options:
            expanded = [(*partial, option) for partial in partials for option in options]
            expanded.sort(key=lambda partial: sum(len(plan.station_ids) for plan in partial))
            partials = expanded[: self.beam_width]
        return partials
