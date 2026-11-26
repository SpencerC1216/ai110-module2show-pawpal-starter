"""Automated tests for the PawPal+ logic layer."""

from datetime import date, timedelta

import pytest

from pawpal_system import (CareTask, DailyPlan, Owner, Pet, Scheduler, Task,
                           add_minutes)

TODAY = date(2026, 11, 25)


@pytest.fixture
def owner():
    """An owner with two pets and no tasks."""
    o = Owner("Jordan", available_minutes=60, day_start="08:00")
    o.add_pet(Pet("Mochi", "dog"))
    o.add_pet(Pet("Luna", "cat"))
    return o


def add(owner, pet, title, minutes, priority="medium", time=None, frequency="once", day=TODAY):
    """Shortcut: create a task for `pet` and return it."""
    return owner.get_pet(pet).add_task(
        CareTask(title, minutes, priority, frequency, time=time, due_date=day))


# --- Phase 2 basics ------------------------------------------------------- #
def test_mark_complete_changes_status():
    task = CareTask("Breakfast", 10)
    assert task.completed is False
    task.mark_complete()
    assert task.completed is True


def test_add_task_increases_pet_task_count():
    pet = Pet("Mochi", "dog")
    assert len(pet.tasks) == 0
    pet.add_task(CareTask("Walk", 30))
    assert len(pet.tasks) == 1
    assert pet.tasks[0].pet_name == "Mochi"


def test_task_alias_is_caretask():
    assert Task is CareTask


# --- Validation ----------------------------------------------------------- #
@pytest.mark.parametrize("kwargs", [
    {"priority": "urgent"}, {"frequency": "monthly"},
    {"time": "25:00"}, {"time": "lunch"}, {"duration_minutes": 0},
])
def test_invalid_task_fields_are_rejected(kwargs):
    base = {"title": "X", "duration_minutes": 10}
    with pytest.raises(ValueError):
        CareTask(**{**base, **kwargs})


def test_time_is_normalized_to_zero_padded():
    assert CareTask("Pill", 5, time="7:5").time == "07:05"


def test_duplicate_pet_names_rejected(owner):
    with pytest.raises(ValueError):
        owner.add_pet(Pet("mochi", "dog"))


def test_remove_task_removes_only_first_match():
    pet = Pet("Mochi", "dog")
    pet.add_task(CareTask("Walk", 10))
    pet.add_task(CareTask("Walk", 20))
    assert pet.remove_task("Walk") is True
    assert [t.duration_minutes for t in pet.tasks] == [20]
    assert pet.remove_task("Nope") is False


def test_add_minutes_refuses_to_cross_midnight():
    assert add_minutes("23:30", 29) == "23:59"
    with pytest.raises(ValueError):
        add_minutes("23:30", 30)


# --- Sorting -------------------------------------------------------------- #
def test_sort_by_time_is_chronological_with_flexible_last(owner):
    add(owner, "Mochi", "Dinner", 10, time="18:00")
    add(owner, "Luna", "Toy", 10)                     # flexible
    add(owner, "Mochi", "Walk", 10, time="07:00")
    add(owner, "Luna", "Pill", 10, time="9:15")       # unpadded on purpose
    titles = [t.title for t in Scheduler.sort_by_time(owner.all_tasks())]
    assert titles == ["Walk", "Pill", "Dinner", "Toy"]


def test_sort_by_priority_then_time(owner):
    add(owner, "Mochi", "Low early", 10, "low", time="06:00")
    add(owner, "Mochi", "High late", 10, "high", time="20:00")
    add(owner, "Luna", "High early", 10, "high", time="07:00")
    titles = [t.title for t in Scheduler.sort_by_priority(owner.all_tasks())]
    assert titles == ["High early", "High late", "Low early"]


# --- Filtering ------------------------------------------------------------ #
def test_filter_by_pet_and_status(owner):
    walk = add(owner, "Mochi", "Walk", 10)
    add(owner, "Mochi", "Feed", 10)
    add(owner, "Luna", "Pill", 5)
    walk.mark_complete()
    s = Scheduler(owner)
    assert {t.title for t in s.filter_tasks(pet_name="mochi")} == {"Walk", "Feed"}
    assert [t.title for t in s.filter_tasks(pet_name="Mochi", completed=False)] == ["Feed"]
    assert [t.title for t in s.filter_tasks(completed=True)] == ["Walk"]


def test_pet_with_no_tasks_gives_empty_results(owner):
    s = Scheduler(owner)
    assert s.filter_tasks(pet_name="Luna") == []
    plan = DailyPlan(owner, TODAY)
    assert plan.build() == [] and plan.total_minutes() == 0


# --- Recurrence ----------------------------------------------------------- #
def test_completing_daily_task_creates_tomorrows_task(owner):
    feed = add(owner, "Mochi", "Feed", 10, time="07:30", frequency="daily")
    nxt = Scheduler(owner).mark_task_complete(feed)
    assert feed.completed is True
    assert nxt.due_date == TODAY + timedelta(days=1)
    assert (nxt.time, nxt.completed, nxt.pet_name) == ("07:30", False, "Mochi")
    assert nxt in owner.get_pet("Mochi").tasks


def test_completing_weekly_task_schedules_next_week(owner):
    brush = add(owner, "Luna", "Brush", 15, frequency="weekly")
    assert Scheduler(owner).mark_task_complete(brush).due_date == TODAY + timedelta(weeks=1)


def test_one_off_task_does_not_recur(owner):
    vet = add(owner, "Luna", "Vet", 60)
    assert Scheduler(owner).mark_task_complete(vet) is None
    assert len(owner.get_pet("Luna").tasks) == 1


def test_completing_twice_does_not_duplicate(owner):
    feed = add(owner, "Mochi", "Feed", 10, frequency="daily")
    s = Scheduler(owner)
    s.mark_task_complete(feed)
    assert s.mark_task_complete(feed) is None
    assert len(owner.get_pet("Mochi").tasks) == 2


# --- Conflicts ------------------------------------------------------------ #
def test_same_time_tasks_are_flagged(owner):
    add(owner, "Mochi", "Breakfast", 10, time="07:30")
    add(owner, "Luna", "Pill", 5, time="07:30")
    warnings = Scheduler.detect_conflicts(owner.all_tasks())
    assert len(warnings) == 1
    assert "Breakfast" in warnings[0] and "Pill" in warnings[0]


def test_overlapping_windows_are_flagged_for_same_pet(owner):
    add(owner, "Mochi", "Walk", 30, time="07:00")     # 07:00–07:30
    add(owner, "Mochi", "Feed", 10, time="07:15")
    warnings = Scheduler.detect_conflicts(owner.all_tasks())
    assert len(warnings) == 1 and "both for Mochi" in warnings[0]


def test_back_to_back_and_completed_tasks_do_not_conflict(owner):
    add(owner, "Mochi", "Walk", 30, time="07:00")
    add(owner, "Mochi", "Feed", 10, time="07:30")     # starts exactly when walk ends
    add(owner, "Luna", "Pill", 5, time="07:05").mark_complete()
    add(owner, "Luna", "Toy", 5, time="07:05", day=TODAY + timedelta(days=1))
    assert Scheduler.detect_conflicts(owner.all_tasks()) == []


# --- Free slots and the daily plan ---------------------------------------- #
def test_find_next_slot_uses_first_gap_that_fits():
    busy = [(480, 510), (520, 600)]                    # 08:00–08:30, 08:40–10:00
    assert Scheduler.find_next_slot(busy, 10, 480) == 510
    assert Scheduler.find_next_slot(busy, 15, 480) == 600
    assert Scheduler.find_next_slot([], 30, 1430) is None


def test_plan_never_exceeds_budget_and_explains_skips(owner):
    add(owner, "Mochi", "Walk", 40, "high")
    add(owner, "Luna", "Groom", 30, "low")
    add(owner, "Luna", "Pill", 5, "high")
    plan = DailyPlan(owner, TODAY)
    plan.build()
    assert plan.total_minutes() <= owner.available_minutes
    assert [t.title for t in plan.skipped] == ["Groom"]
    assert "only 15 min" in plan.explain()


def test_plan_keeps_fixed_times_and_fits_flexible_around_them(owner):
    add(owner, "Mochi", "Walk", 30, "high", time="08:00")
    add(owner, "Luna", "Play", 15, "medium")          # flexible
    plan = DailyPlan(owner, TODAY)
    entries = [(start, t.title) for start, t in plan.build()]
    assert entries == [("08:00", "Walk"), ("08:30", "Play")]


def test_plan_ignores_other_days_and_completed_tasks(owner):
    add(owner, "Mochi", "Tomorrow", 10, day=TODAY + timedelta(days=1))
    add(owner, "Mochi", "Done", 10).mark_complete()
    add(owner, "Mochi", "Today", 10)
    plan = DailyPlan(owner, TODAY)
    assert [t.title for _, t in plan.build()] == ["Today"]


def test_plan_reports_conflicting_fixed_tasks(owner):
    add(owner, "Mochi", "Breakfast", 10, "high", time="07:30")
    add(owner, "Luna", "Pill", 5, "high", time="07:30")
    plan = DailyPlan(owner, TODAY)
    plan.build()
    assert len(plan.entries) == 2 and len(plan.warnings) == 1


# --- Persistence (Challenge 2) -------------------------------------------- #
def test_save_and_load_json_round_trip(owner, tmp_path):
    add(owner, "Mochi", "Feed", 10, "high", time="07:30", frequency="daily")
    add(owner, "Luna", "Vet", 60).mark_complete()
    path = tmp_path / "data.json"
    owner.save_to_json(str(path))
    loaded = Owner.load_from_json(str(path))
    assert loaded.to_dict() == owner.to_dict()
    feed = loaded.get_pet("Mochi").tasks[0]
    assert (feed.pet_name, feed.due_date, feed.time) == ("Mochi", TODAY, "07:30")
    assert loaded.get_pet("Luna").tasks[0].completed is True
