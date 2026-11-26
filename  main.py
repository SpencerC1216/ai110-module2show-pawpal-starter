"""CLI demo: verify PawPal+ logic in the terminal before touching the UI."""

from datetime import date

from pawpal_system import CareTask, DailyPlan, Owner, Pet, Scheduler

PRIORITY_ICON = {"high": "🔴", "medium": "🟡", "low": "🟢"}


def heading(text: str) -> None:
    """Print a section heading."""
    print(f"\n━━ {text} " + "━" * max(0, 50 - len(text)))


def print_tasks(tasks: list[CareTask]) -> None:
    """Print tasks as an aligned table."""
    if not tasks:
        print("  (none)")
        return
    print(f"  {'Date':<10} {'Time':<5}  {'Pet':<6} {'Task':<16} {'Min':>3}  Pri  Repeats  Done")
    for t in tasks:
        print(f"  {t.due_date!s:<10} {t.time or 'any':<5}  {t.pet_name:<6} {t.title:<16} "
              f"{t.duration_minutes:>3}  {PRIORITY_ICON[t.priority]}   {t.frequency:<7}  "
              f"{'✅' if t.completed else '⬜'}")


def main() -> None:
    today = date.today()
    owner = Owner("Jordan", available_minutes=100, day_start="07:00")
    mochi = owner.add_pet(Pet("Mochi", "dog", "Shiba Inu"))
    luna = owner.add_pet(Pet("Luna", "cat"))

    # Added deliberately out of order to prove sorting works.
    luna.add_task(CareTask("Brush coat", 15, "low", "weekly", time="19:00"))
    mochi.add_task(CareTask("Evening walk", 30, "medium", "daily", time="18:00"))
    mochi.add_task(CareTask("Breakfast", 10, "high", "daily", time="07:30"))
    luna.add_task(CareTask("Thyroid pill", 5, "high", "daily", time="07:30"))  # same time as Breakfast
    mochi.add_task(CareTask("Puzzle toy", 20, "medium"))                       # flexible
    luna.add_task(CareTask("Vet visit", 60, "high", time="14:00"))             # too big for budget

    scheduler = Scheduler(owner)

    heading(f"🐾 Today's Schedule — {today:%A %b %d} (sorted by time)")
    print_tasks(scheduler.todays_tasks())

    heading("Sorted by priority, then time")
    print_tasks(scheduler.sort_by_priority(scheduler.filter_tasks(day=today)))

    heading("Conflict check")
    for warning in scheduler.detect_conflicts(scheduler.todays_tasks()) or ["✅ No conflicts"]:
        print(" ", warning)

    heading("Daily plan (100-minute budget)")
    plan = DailyPlan(owner, today)
    plan.build()
    print(plan.explain())

    heading("Complete Breakfast + Brush coat → recurrence")
    by_title = {t.title: t for t in owner.all_tasks()}
    for task in (by_title["Breakfast"], by_title["Brush coat"]):
        follow_up = scheduler.mark_task_complete(task)
        print(f"  Done: {task.title}. Next: {follow_up.title} on {follow_up.due_date} at {follow_up.time}")

    heading("Filter: Mochi's tasks")
    print_tasks(scheduler.sort_by_time(scheduler.filter_tasks(pet_name="Mochi")))

    heading("Filter: completed tasks")
    print_tasks(scheduler.filter_tasks(completed=True))


if __name__ == "__main__":
    main()
