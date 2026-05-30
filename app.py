from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from scheduler import SchedulerEngine
from scheduler.models import format_time


ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"


@st.cache_data
def scenario_files() -> list[Path]:
    return sorted(DATA_DIR.glob("scenario*.json"))


@st.cache_resource
def engine() -> SchedulerEngine:
    return SchedulerEngine.from_files(DATA_DIR / "route.json")


def bus_input_rows(schedule) -> list[dict[str, object]]:
    return [
        {
            "Bus": bus_schedule.bus.id,
            "Operator": bus_schedule.bus.operator,
            "Direction": bus_schedule.bus.direction,
            "Departure": format_time(bus_schedule.bus.departure_time),
            "Selected Stops": ", ".join(bus_schedule.plan.station_ids),
        }
        for bus_schedule in schedule.bus_schedules
    ]


def timetable_rows(schedule) -> list[dict[str, object]]:
    rows = []
    for bus_schedule in schedule.bus_schedules:
        rows.extend(bus_schedule.as_rows())
    return rows


def station_rows(schedule, station_id: str) -> list[dict[str, object]]:
    return [
        event.as_row()
        for event in sorted(
            schedule.station_timelines.get(station_id, []),
            key=lambda item: item.charge_start_min,
        )
    ]


def main() -> None:
    st.set_page_config(page_title="Bus Charging Scheduler", layout="wide")
    st.title("Bus Charging Scheduler")

    files = scenario_files()
    labels = {path.stem: path for path in files}
    selected_label = st.sidebar.selectbox("Scenario", list(labels))

    scheduler = engine()
    scenario = scheduler.load_scenario(labels[selected_label])
    schedule = scheduler.schedule(scenario)

    st.sidebar.subheader("Weights")
    st.sidebar.metric("Individual", scenario.weights.individual)
    st.sidebar.metric("Operator", scenario.weights.operator)
    st.sidebar.metric("Overall", scenario.weights.overall)

    metric_cols = st.columns(4)
    metric_cols[0].metric("Total Score", f"{schedule.score:.1f}")
    metric_cols[1].metric("Max Individual Wait", f"{schedule.score_breakdown['individual']:.0f} min")
    metric_cols[2].metric("Operator Gap", f"{schedule.score_breakdown['operator']:.0f} min")
    metric_cols[3].metric("Network Wait", f"{schedule.score_breakdown['overall']:.0f} min")

    st.subheader("Scenario Input")
    st.dataframe(pd.DataFrame(bus_input_rows(schedule)), use_container_width=True, hide_index=True)

    st.subheader("Per Bus Timetable")
    st.dataframe(pd.DataFrame(timetable_rows(schedule)), use_container_width=True, hide_index=True)

    st.subheader("Per Station View")
    tabs = st.tabs(list(scheduler.route.stations))
    for tab, station_id in zip(tabs, scheduler.route.stations):
        with tab:
            rows = station_rows(schedule, station_id)
            if rows:
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            else:
                st.info("No charging events scheduled.")


if __name__ == "__main__":
    main()
