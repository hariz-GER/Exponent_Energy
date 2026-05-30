from __future__ import annotations

import json
from pathlib import Path

from .models import Bus, Route, Scenario, Segment, Station, Weights, parse_time


def load_route(path: str | Path) -> Route:
    payload = json.loads(Path(path).read_text())
    segments = tuple(
        Segment(
            start=item["start"],
            end=item["end"],
            distance_km=int(item["distance_km"]),
            duration_min=int(item["duration_min"]),
        )
        for item in payload["segments"]
    )
    stations = {
        item["id"]: Station(id=item["id"], chargers=int(item.get("chargers", 1)))
        for item in payload["stations"]
    }
    return Route(
        route_id=payload["route_id"],
        endpoints=tuple(payload["endpoints"]),
        segments=segments,
        stations=stations,
    )


def load_scenario(path: str | Path) -> Scenario:
    payload = json.loads(Path(path).read_text())
    weights_payload = payload.get("weights", {})
    weights = Weights(
        individual=float(weights_payload.get("individual", 1.0)),
        operator=float(weights_payload.get("operator", 1.0)),
        overall=float(weights_payload.get("overall", 1.0)),
    )
    buses = tuple(
        Bus(
            id=item["id"],
            operator=item["operator"],
            direction=item["direction"],
            departure_time=parse_time(item["departure_time"]),
        )
        for item in payload["buses"]
    )
    return Scenario(
        scenario_name=payload["scenario_name"],
        weights=weights,
        buses=buses,
    )
