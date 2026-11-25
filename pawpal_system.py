"""PawPal+ logic layer.

Owner holds the constraints, Pet groups tasks, CareTask knows its own
cost/importance, Scheduler retrieves and organizes tasks across pets, and
DailyPlan turns them into a timed plan that fits the owner's day.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

PRIORITY_SCORES = {"high": 3, "medium": 2, "low": 1}
FREQUENCIES = ("once", "daily", "weekly")
MINUTES_PER_DAY = 24 * 60


def to_minutes(time_str: str) -> int:
    """Convert "HH:MM" to minutes after midnight."""
    parsed = datetime.strptime(time_str, "%H:%M")
    return parsed.hour * 60 + parsed.minute


def add_minutes(time_str: str, minutes: int) -> str:
    """Advance a "HH:MM" string by some minutes; raise ValueError past midnight.

    The plan covers a single day, so rolling over to 00:xx would silently put a
    task on the wrong day. Callers check first and skip the task instead.
    """
    total = to_minutes(time_str) + minutes
    if total >= MINUTES_PER_DAY:
        raise ValueError(f"{time_str} + {minutes} min runs past midnight")
    return f"{total // 60:02d}:{total % 60:02d}"


def _as_date(value: date | str) -> date:
    """Accept a date or a "YYYY-MM-DD" string."""
    return value if isinstance(value, date) else date.fromisoformat(value)


@dataclass
class CareTask:
    """A single unit of pet care: what to do, how long it takes, how much it matters."""

    title: str
    duration_minutes: int
    priority: str = "medium"
    frequency: str = "once"            # "once" | "daily" | "weekly"
    time: Optional[str] = None         # preferred "HH:MM"; None = flexible
    due_date: date = field(default_factory=date.today)
    completed: bool = False
    pet_name: str = ""                 # set by Pet.add_task

    def __post_init__(self) -> None:
        """Validate and normalize fields so later logic can trust them."""
        self.priority = self.priority.lower()
        self.frequency = self.frequency.lower()
        if self.priority not in PRIORITY_SCORES:
            raise ValueError(f"Unknown priority {self.priority!r}; use high, medium or low")
        if self.frequency not in FREQUENCIES:
            raise ValueError(f"Unknown frequency {self.frequency!r}; use {', '.join(FREQUENCIES)}")
        if self.duration_minutes <= 0:
            raise ValueError("duration_minutes must be positive")
        if self.time is not None:
            # Normalize "7:5" -> "07:05" so string sorting stays chronological.
            self.time = add_minutes(self.time, 0)
        self.due_date = _as_date(self.due_date)

    def priority_score(self) -> int:
        """Return 3/2/1 for high/medium/low (bad values are rejected at creation)."""
        return PRIORITY_SCORES[self.priority]

    def fits_in(self, minutes_left: int) -> bool:
        """Return True if this task can still be scheduled in the time remaining."""
        return self.duration_minutes <= minutes_left

    def mark_complete(self) -> None:
        """Mark this task as done."""
        self.completed = True

    def __repr__(self) -> str:
        return (
            f"CareTask({self.title!r}, {self.duration_minutes}, {self.priority!r})"
        )


Task = CareTask  # the assignment calls it Task; same class


@dataclass
class Pet:
    """One animal, and the care tasks that belong to it."""

    name: str
    species: str
    breed: str = ""
    tasks: list[CareTask] = field(default_factory=list)

    def add_task(self, task: CareTask) -> CareTask:
        """Attach a task to this pet and stamp it with the pet's name."""
        task.pet_name = self.name
        self.tasks.append(task)
        return task

    def remove_task(self, title: str) -> bool:
        """Remove the first task with this title; return True if one was removed.

        Only the first match goes, so a duplicate title can't wipe out
        several tasks by accident.
        """
        for i, task in enumerate(self.tasks):
            if task.title == title:
                del self.tasks[i]
                return True
        return False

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
        self.day_start = add_minutes(day_start, 0)
        self.pets: list[Pet] = []

    def add_pet(self, pet: Pet) -> Pet:
        """Attach a pet; pet names must be unique (case-insensitive)."""
        if self.get_pet(pet.name) is not None:
            raise ValueError(f"{self.name} already has a pet named {pet.name!r}")
        self.pets.append(pet)
        return pet

    def get_pet(self, name: str) -> Optional[Pet]:
        """Find a pet by name, ignoring case; None if missing."""
        return next((p for p in self.pets if p.name.lower() == name.lower()), None)

    def all_tasks(self) -> list[CareTask]:
        """Return every task across every pet, flattened into one list."""
        return [task for pet in self.pets for task in pet.tasks]

    def __repr__(self) -> str:
        return f"Owner({self.name!r}, {self.available_minutes} min)"


class Scheduler:
    """The 'brain': retrieves and organizes tasks across all of an owner's pets."""

    def __init__(self, owner: Owner) -> None:
        self.owner = owner

    def todays_tasks(self, day: date | str | None = None) -> list[CareTask]:
        """Pending tasks due on the given day (default today), in time order."""
        day = _as_date(day) if day is not None else date.today()
        due = [t for t in self.owner.all_tasks() if t.due_date == day and not t.completed]
        return sorted(due, key=lambda t: (t.time is None, t.time or ""))


class DailyPlan:
    """Builds and explains one day's plan within the owner's time budget."""

    def __init__(self, owner: Owner, date: date | str) -> None:
        self.owner = owner
        self.date = _as_date(date)
        # Each entry is a (start_time, CareTask) pair, e.g. ("08:00", task).
        self.entries: list[tuple[str, CareTask]] = []
        self.skipped: list[CareTask] = []
        self.reasons: dict[int, str] = {}   # id(task) -> why it was scheduled/skipped

    def build(self) -> list[tuple[str, CareTask]]:
        """Pick tasks by priority (ties: shorter first) and lay them out back to back."""
        self.entries, self.skipped, self.reasons = [], [], {}
        candidates = Scheduler(self.owner).todays_tasks(self.date)
        candidates.sort(key=lambda t: (-t.priority_score(), t.duration_minutes))

        minutes_left = self.owner.available_minutes
        clock = self.owner.day_start
        for task in candidates:
            if not task.fits_in(minutes_left):
                self.skipped.append(task)
                self.reasons[id(task)] = (f"needs {task.duration_minutes} min but only "
                                          f"{minutes_left} min of your budget is left")
                continue
            try:
                end = add_minutes(clock, task.duration_minutes)
            except ValueError:
                self.skipped.append(task)
                self.reasons[id(task)] = "would run past midnight"
                continue
            self.entries.append((clock, task))
            minutes_left -= task.duration_minutes
            self.reasons[id(task)] = f"{task.priority} priority, fits ({minutes_left} min left after)"
            clock = end
        return self.entries

    def total_minutes(self) -> int:
        """Summed duration of scheduled tasks (never more than the budget)."""
        return sum(task.duration_minutes for _, task in self.entries)

    def explain(self) -> str:
        """Readable account of why each task was scheduled or skipped."""
        lines = [f"Plan for {self.owner.name} on {self.date} "
                 f"({self.total_minutes()}/{self.owner.available_minutes} min used)"]
        for start, task in self.entries:
            lines.append(f"  ✓ {start} {task.pet_name}: {task.title} — {self.reasons[id(task)]}")
        for task in self.skipped:
            lines.append(f"  ✗ {task.pet_name}: {task.title} — skipped, {self.reasons[id(task)]}")
        return "\n".join(lines)

    def __repr__(self) -> str:
        return (
            f"DailyPlan({self.owner.name!r}, '{self.date}', "
            f"{len(self.entries)} scheduled, {len(self.skipped)} skipped)"
        )
