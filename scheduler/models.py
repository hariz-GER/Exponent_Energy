from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


MINUTES_PER_DAY = 24 * 60


def parse_time(value: str) -> int:
    hours, minutes = value.strip().split(":")
    return int(hours) * 60 + int(minutes)


def format_time(minutes: int) -> str:
    day_offset, minute_of_day = divmod(minutes, MINUTES_PER_DAY)
    hours, mins = divmod(minute_of_day, 60)
    suffix = f"+{day_offset}d" if day_offset else ""
    return f"{hours:02d}:{mins:02d}{suffix}"


@dataclass(frozen=True)
class Segment:
    start: str
    end: str
    distance_km: int
    duration_min: int


@dataclass(frozen=True)
class Station:
    id: str
    chargers: int = 1


@dataclass(frozen=True)
class Route:
    route_id: str
    endpoints: tuple[str, str]
    segments: tuple[Segment, ...]
    stations: dict[str, Station]

    @property
    def forward_nodes(self) -> list[str]:
        return [self.segments[0].start, *[segment.end for segment in self.segments]]

    def nodes_for_direction(self, direction: str) -> list[str]:
        nodes = self.forward_nodes
        if direction == "forward":
            return nodes
        if direction == "reverse":
            return list(reversed(nodes))
        raise ValueError(f"Unsupported direction: {direction}")

    def segment_between(self, start: str, end: str) -> Segment:
        for segment in self.segments:
            if segment.start == start and segment.end == end:
                return segment
            if segment.start == end and segment.end == start:
                return Segment(start=start, end=end, distance_km=segment.distance_km, duration_min=segment.duration_min)
        raise KeyError(f"No segment between {start} and {end}")


@dataclass(frozen=True)
class Bus:
    id: str
    operator: str
    direction: str
    departure_time: int


@dataclass(frozen=True)
class Weights:
    individual: float = 1.0
    operator: float = 1.0
    overall: float = 1.0


@dataclass(frozen=True)
class Scenario:
    scenario_name: str
    weights: Weights
    buses: tuple[Bus, ...]


@dataclass(frozen=True)
class ChargePlan:
    bus_id: str
    station_ids: tuple[str, ...]


@dataclass
class ChargeEvent:
    bus_id: str
    operator: str
    station_id: str
    arrival_min: int
    wait_min: int
    charge_start_min: int
    charge_end_min: int

    def as_row(self) -> dict[str, Any]:
        return {
            "Bus": self.bus_id,
            "Operator": self.operator,
            "Charge Station": self.station_id,
            "Arrival Time": format_time(self.arrival_min),
            "Wait Time (min)": self.wait_min,
            "Charge Start": format_time(self.charge_start_min),
            "Charge End": format_time(self.charge_end_min),
        }


@dataclass
class BusSchedule:
    bus: Bus
    plan: ChargePlan
    events: list[ChargeEvent] = field(default_factory=list)
    final_arrival_min: int = 0
    route_delay_min: int = 0
    feasible: bool = True
    violations: list[str] = field(default_factory=list)

    @property
    def total_wait_min(self) -> int:
        return sum(event.wait_min for event in self.events)

    def as_rows(self) -> list[dict[str, Any]]:
        if not self.events:
            return [
                {
                    "Bus": self.bus.id,
                    "Operator": self.bus.operator,
                    "Charge Station": "None",
                    "Arrival Time": "-",
                    "Wait Time (min)": 0,
                    "Charge Start": "-",
                    "Charge End": "-",
                    "Final Arrival": format_time(self.final_arrival_min),
                    "Route Delay (min)": self.route_delay_min,
                }
            ]

        rows = []
        for event in self.events:
            row = event.as_row()
            row["Final Arrival"] = format_time(self.final_arrival_min)
            row["Route Delay (min)"] = self.route_delay_min
            rows.append(row)
        return rows


@dataclass
class Schedule:
    scenario_name: str
    bus_schedules: list[BusSchedule]
    score: float
    score_breakdown: dict[str, float]
    weights: Weights
    station_timelines: dict[str, list[ChargeEvent]]

    def all_events(self) -> list[ChargeEvent]:
        return [event for bus_schedule in self.bus_schedules for event in bus_schedule.events]
