"""CLI demo: verify PawPal+ logic in the terminal before touching the UI."""

from datetime import date

from pawpal_system import CareTask, DailyPlan, Owner, Pet, Scheduler


def print_schedule(tasks: list[CareTask]) -> None:
    """Print tasks as an aligned table."""
    print(f"  {'Time':<6} {'Pet':<7} {'Task':<20} {'Min':>4}  Priority")
    print("  " + "-" * 48)
    for t in tasks:
        print(f"  {t.time or 'any':<6} {t.pet_name:<7} {t.title:<20} {t.duration_minutes:>4}  {t.priority}")


def main() -> None:
    today = date.today()
    owner = Owner("Jordan", available_minutes=60, day_start="07:00")
    mochi = owner.add_pet(Pet("Mochi", "dog", "Shiba Inu"))
    luna = owner.add_pet(Pet("Luna", "cat"))

    mochi.add_task(CareTask("Morning walk", 30, "high", "daily", time="07:00"))
    mochi.add_task(CareTask("Breakfast", 10, "high", "daily", time="07:30"))
    luna.add_task(CareTask("Thyroid pill", 5, "high", "daily", time="08:00"))
    luna.add_task(CareTask("Brush coat", 15, "low", "weekly", time="19:00"))
    mochi.add_task(CareTask("Puzzle toy", 20, "medium", time="18:00"))

    print(f"\n🐾 Today's Schedule — {today:%A %b %d}\n")
    print_schedule(Scheduler(owner).todays_tasks(today))

    plan = DailyPlan(owner, today)
    plan.build()
    print("\n" + plan.explain())


if __name__ == "__main__":
    main()
