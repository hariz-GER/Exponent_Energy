from pathlib import Path

from scheduler import SchedulerEngine


ROOT = Path(__file__).resolve().parents[1]


def test_single_bus_uses_practical_default_stops() -> None:
    engine = SchedulerEngine.from_files(ROOT / "data" / "route.json")
    scenario = engine.load_scenario(ROOT / "data" / "scenario1.json")

    schedule = engine.schedule(scenario)

    assert schedule.bus_schedules[0].plan.station_ids == ("B", "D")
    assert schedule.bus_schedules[0].total_wait_min == 0


def test_reverse_bus_default_stops_are_direction_aware() -> None:
    engine = SchedulerEngine.from_files(ROOT / "data" / "route.json")
    scenario = engine.load_scenario(ROOT / "data" / "scenario2.json")

    reverse_schedule = [
        bus_schedule
        for bus_schedule in engine.schedule(scenario).bus_schedules
        if bus_schedule.bus.direction == "reverse"
    ][0]

    assert reverse_schedule.plan.station_ids == ("C", "A")


def test_all_scenarios_satisfy_hard_rules() -> None:
    engine = SchedulerEngine.from_files(ROOT / "data" / "route.json")

    for scenario_path in sorted((ROOT / "data").glob("scenario*.json")):
        scenario = engine.load_scenario(scenario_path)
        schedule = engine.schedule(scenario)

        assert engine.optimizer.validate(schedule) == []
