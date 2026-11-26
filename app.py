from datetime import date, datetime
from pathlib import Path

import streamlit as st

from pawpal_system import CareTask, DailyPlan, Owner, Pet, Scheduler, from_minutes, to_minutes

DATA_FILE = Path(__file__).with_name("data.json")
PRIORITY_ICON = {"high": "🔴 high", "medium": "🟡 medium", "low": "🟢 low"}
SPECIES_ICON = {"dog": "🐶", "cat": "🐱"}

st.set_page_config(page_title="PawPal+", page_icon="🐾", layout="wide")

# --- Application memory ---------------------------------------------------
# Streamlit reruns this script on every click, so the Owner lives in
# session_state and is created (or loaded from data.json) only once.
if "owner" not in st.session_state:
    st.session_state.owner = (Owner.load_from_json(str(DATA_FILE)) if DATA_FILE.exists()
                              else Owner("Jordan", available_minutes=90, day_start="08:00"))
owner: Owner = st.session_state.owner
scheduler = Scheduler(owner)


def task_rows(tasks: list[CareTask]) -> list[dict]:
    """Table rows for a list of tasks."""
    return [{"Date": str(t.due_date), "Time": t.time or "flexible",
             "Pet": t.pet_name, "Task": t.title, "Minutes": t.duration_minutes,
             "Priority": PRIORITY_ICON[t.priority], "Repeats": t.frequency,
             "Status": "✅ done" if t.completed else "⬜ to do"} for t in tasks]


def task_label(t: CareTask) -> str:
    """Short human label for a task in pickers."""
    return f"{t.pet_name}: {t.title} ({t.due_date:%b %d} {t.time or 'flexible'})"


# --- Sidebar: owner + save/load --------------------------------------------
with st.sidebar:
    st.header("👤 Owner")
    owner.name = st.text_input("Name", value=owner.name)
    owner.available_minutes = int(st.number_input(
        "Minutes available for pet care today", 0, 1440, owner.available_minutes, step=5))
    owner.day_start = st.time_input(
        "My day starts at", datetime.strptime(owner.day_start, "%H:%M").time()).strftime("%H:%M")

    st.divider()
    st.subheader("💾 Data")
    c1, c2 = st.columns(2)
    if c1.button("Save", width="stretch"):
        owner.save_to_json(str(DATA_FILE))
        st.success("Saved to data.json")
    if c2.button("Reload", width="stretch", disabled=not DATA_FILE.exists()):
        st.session_state.owner = Owner.load_from_json(str(DATA_FILE))
        st.rerun()

st.title("🐾 PawPal+")
st.caption(f"Hi {owner.name}! Plan your pets' care around the time you actually have.")

tab_pets, tab_tasks, tab_plan = st.tabs(["🐾 Pets", "📋 Tasks", "🗓️ Today's plan"])

# --- Pets -------------------------------------------------------------------
with tab_pets:
    with st.form("add_pet", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        pet_name = c1.text_input("Pet name")
        species = c2.selectbox("Species", ["dog", "cat", "other"])
        breed = c3.text_input("Breed (optional)")
        if st.form_submit_button("➕ Add pet"):
            if not pet_name.strip():
                st.error("Give your pet a name first.")
            else:
                try:
                    owner.add_pet(Pet(pet_name.strip(), species, breed.strip()))
                    st.success(f"Added {pet_name.strip()}!")
                except ValueError as err:
                    st.error(str(err))

    if owner.pets:
        cols = st.columns(min(len(owner.pets), 4))
        for col, pet in zip(cols * 10, owner.pets):
            pending = sum(not t.completed for t in pet.tasks)
            col.metric(f"{SPECIES_ICON.get(pet.species, '🐾')} {pet.name}",
                       f"{pending} to do", pet.breed or pet.species, delta_color="off")
    else:
        st.info("No pets yet — add your first one above.")

# --- Tasks ------------------------------------------------------------------
with tab_tasks:
    if not owner.pets:
        st.info("Add a pet first, then give it tasks.")
    else:
        with st.form("add_task", clear_on_submit=True):
            c1, c2, c3 = st.columns([1, 2, 1])
            target = c1.selectbox("Pet", [p.name for p in owner.pets])
            title = c2.text_input("Task", placeholder="Morning walk")
            duration = c3.number_input("Minutes", 1, 240, 20)
            c1, c2, c3, c4 = st.columns(4)
            priority = c1.selectbox("Priority", ["high", "medium", "low"], index=1)
            frequency = c2.selectbox("Repeats", ["once", "daily", "weekly"])
            due = c3.date_input("Date", date.today())
            when = c4.text_input("Time (HH:MM)", placeholder="blank = flexible")
            if st.form_submit_button("➕ Add task"):
                try:
                    if not title.strip():
                        raise ValueError("Give the task a name.")
                    owner.get_pet(target).add_task(CareTask(
                        title.strip(), int(duration), priority, frequency,
                        time=when.strip() or None, due_date=due))
                    st.success(f"Added “{title.strip()}” for {target}.")
                except ValueError as err:
                    st.error(f"Couldn't add task: {err}")

        st.markdown("#### Your tasks")
        c1, c2, c3 = st.columns(3)
        pet_filter = c1.selectbox("Show pet", ["All pets"] + [p.name for p in owner.pets])
        status_filter = c2.radio("Status", ["To do", "Done", "All"], horizontal=True)
        order = c3.radio("Sort by", ["Time", "Priority"], horizontal=True)

        shown = scheduler.filter_tasks(
            pet_name=None if pet_filter == "All pets" else pet_filter,
            completed={"To do": False, "Done": True, "All": None}[status_filter])
        shown = scheduler.sort_by_time(shown) if order == "Time" else scheduler.sort_by_priority(shown)

        for warning in scheduler.detect_conflicts(shown):
            st.warning(warning + " — consider moving one of them.")
        if shown:
            st.dataframe(task_rows(shown), hide_index=True, width="stretch")
        else:
            st.info("No tasks match these filters.")

        pending = scheduler.sort_by_time(scheduler.filter_tasks(completed=False))
        if pending:
            c1, c2 = st.columns([3, 1])
            # Select by index: Streamlit hands back a *copy* of object options,
            # and completing a copy would leave the real task untouched.
            idx = c1.selectbox("Mark a task done", range(len(pending)),
                               format_func=lambda i: task_label(pending[i]))
            if c2.button("✅ Complete", width="stretch"):
                choice = pending[idx]
                nxt = scheduler.mark_task_complete(choice)
                msg = f"Nice! {choice.title} is done."
                if nxt:
                    msg += f" Next {nxt.frequency} one added for {nxt.due_date:%a %b %d}."
                st.session_state.flash = msg
                st.rerun()
        if "flash" in st.session_state:
            st.success(st.session_state.pop("flash"))

# --- Plan -------------------------------------------------------------------
with tab_plan:
    plan_day = st.date_input("Plan for", date.today(), key="plan_day")
    plan = DailyPlan(owner, plan_day)
    plan.build()

    c1, c2, c3 = st.columns(3)
    c1.metric("Scheduled", len(plan.entries))
    c2.metric("Minutes used", f"{plan.total_minutes()} / {owner.available_minutes}")
    c3.metric("Skipped", len(plan.skipped))
    if owner.available_minutes:
        st.progress(min(plan.total_minutes() / owner.available_minutes, 1.0))

    for warning in plan.warnings:
        st.warning(warning + " — you can't do both at once; consider moving one.")

    if plan.entries:
        st.dataframe([{
            "Start": start,
            "End": from_minutes(to_minutes(start) + t.duration_minutes),
            "Pet": t.pet_name, "Task": t.title, "Priority": PRIORITY_ICON[t.priority],
            "Why": plan.reasons[id(t)]} for start, t in plan.entries],
            hide_index=True, width="stretch")
        if not plan.skipped and not plan.warnings:
            st.success("Everything fits — no conflicts. 🎉")
    else:
        st.info("Nothing to schedule for this day.")

    for t in plan.skipped:
        st.info(f"⏭️ Skipped **{t.pet_name}: {t.title}** — {plan.reasons[id(t)]}")

    with st.expander("Full explanation"):
        st.text(plan.explain())
