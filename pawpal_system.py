"""PawPal+ logic layer.

Class stubs generated from diagrams/uml_draft.mmd. Structure and signatures are
here; the scheduling behavior is not. Fill in one method at a time and add a
test for each before moving on.
"""

PRIORITY_SCORES = {"high": 3, "medium": 2, "low": 1}


class CareTask:
    """A single unit of pet care: what to do, how long it takes, how much it matters."""

    def __init__(
        self,
        title: str,
        duration_minutes: int,
        priority: str = "medium",
        recurring: bool = False,
    ) -> None:
        self.title = title
        self.duration_minutes = duration_minutes
        self.priority = priority
        self.recurring = recurring

    def priority_score(self) -> int:
        """Return a sortable number for this task's priority.

        Higher is more important. Decide what to do with a priority string that
        is not in PRIORITY_SCORES — reject it, or fall back to "medium"?
        """
        raise NotImplementedError

    def fits_in(self, minutes_left: int) -> bool:
        """Return True if this task can still be scheduled in the time remaining."""
        raise NotImplementedError

    def __repr__(self) -> str:
        return (
            f"CareTask({self.title!r}, {self.duration_minutes}, {self.priority!r})"
        )


class Pet:
    """One animal, and the care tasks that belong to it."""

    def __init__(self, name: str, species: str, breed: str = "") -> None:
        self.name = name
        self.species = species
        self.breed = breed
        self.tasks: list[CareTask] = []

    def add_task(self, task: CareTask) -> None:
        """Attach a task to this pet."""
        raise NotImplementedError

    def remove_task(self, title: str) -> bool:
        """Remove the task with this title. Return True if one was removed.

        Decide how to handle two tasks sharing a title — remove the first, or all?
        """
        raise NotImplementedError

    def __repr__(self) -> str:
        return f"Pet({self.name!r}, {self.species!r})"


class Owner:
    """The person doing the care. Holds the constraints the plan must respect."""

    def __init__(
        self,
        name: str,
        available_minutes: int = 120,
        day_start: str = "08:00",
    ) -> None:
        self.name = name
        self.available_minutes = available_minutes
        self.day_start = day_start
        self.pets: list[Pet] = []

    def add_pet(self, pet: Pet) -> None:
        """Attach a pet to this owner."""
        raise NotImplementedError

    def all_tasks(self) -> list[CareTask]:
        """Return every task across every pet, flattened into one list.

        This is what the scheduler sorts. With multiple pets, tasks compete for
        the same time budget.
        """
        raise NotImplementedError

    def __repr__(self) -> str:
        return f"Owner({self.name!r}, {self.available_minutes} min)"


class DailyPlan:
    """The scheduler and its result. The only class that decides what happens when."""

    def __init__(self, owner: Owner, date: str) -> None:
        self.owner = owner
        self.date = date
        # Each entry is a (start_time, CareTask) pair, e.g. ("08:00", task).
        self.entries: list[tuple[str, CareTask]] = []
        self.skipped: list[CareTask] = []

    def build(self) -> list[tuple[str, CareTask]]:
        """Select, order, and time-stamp tasks within the owner's time budget.

        Sketch of the algorithm:
          1. Pull every task via owner.all_tasks().
          2. Sort by priority_score() descending; break ties deliberately
             (shorter-first packs more tasks in, longer-first protects big ones).
          3. Walk the sorted list, tracking minutes_left. Append tasks that
             fits_in(minutes_left) to self.entries with a running clock start
             time; append the rest to self.skipped.
          4. Return self.entries.
        """
        raise NotImplementedError

    def total_minutes(self) -> int:
        """Return the summed duration of scheduled tasks. Should never exceed
        owner.available_minutes — that invariant is worth a test."""
        raise NotImplementedError

    def explain(self) -> str:
        """Return a human-readable account of the plan.

        Cover why each scheduled task earned its slot and why each skipped task
        did not, so the Streamlit UI can show the reasoning, not just the result.
        """
        raise NotImplementedError

    def __repr__(self) -> str:
        return (
            f"DailyPlan({self.owner.name!r}, {self.date!r}, "
            f"{len(self.entries)} scheduled, {len(self.skipped)} skipped)"
        )


def add_minutes(time_str: str, minutes: int) -> str:
    """Advance a "HH:MM" string by some minutes and return "HH:MM".

    Helper for laying out start times in DailyPlan.build(). Decide what happens
    when the clock passes midnight.
    """
    raise NotImplementedError
