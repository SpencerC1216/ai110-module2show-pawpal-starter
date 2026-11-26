"""PawPal+ logic layer.

Owner holds the constraints, Pet groups tasks, CareTask knows its own
cost/importance, Scheduler retrieves and organizes tasks across pets (sorting,
filtering, conflicts, recurrence), and DailyPlan turns them into a timed plan
that fits the owner's day.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

PRIORITY_SCORES = {"high": 3, "medium": 2, "low": 1}
FREQUENCIES = ("once", "daily", "weekly")
RECURRENCE_STEP = {"daily": timedelta(days=1), "weekly": timedelta(weeks=1)}
MINUTES_PER_DAY = 24 * 60


# --------------------------------------------------------------------------- #
# Time helpers
# --------------------------------------------------------------------------- #
def to_minutes(time_str: str) -> int:
    """Convert "HH:MM" to minutes after midnight; ValueError if malformed."""
    try:
        parsed = datetime.strptime(time_str.strip(), "%H:%M")
    except ValueError:
        raise ValueError(f"{time_str!r} is not a valid time; use 24-hour HH:MM, e.g. 07:30") from None
    return parsed.hour * 60 + parsed.minute


def from_minutes(total: int) -> str:
    """Convert minutes after midnight back to "HH:MM"."""
    return f"{total // 60:02d}:{total % 60:02d}"


def add_minutes(time_str: str, minutes: int) -> str:
    """Advance a "HH:MM" string by some minutes; raise ValueError past midnight.

    The plan covers a single day, so rolling over to 00:xx would silently put a
    task on the wrong day. Callers check first and skip the task instead.
    """
    total = to_minutes(time_str) + minutes
    if total >= MINUTES_PER_DAY:
        raise ValueError(f"{time_str} + {minutes} min runs past midnight")
    return from_minutes(total)


def _as_date(value: date | str) -> date:
    """Accept a date or a "YYYY-MM-DD" string."""
    return value if isinstance(value, date) else date.fromisoformat(value)


# --------------------------------------------------------------------------- #
# Data classes
# --------------------------------------------------------------------------- #
@dataclass
class CareTask:
    """A single unit of pet care: what to do, how long it takes, how much it matters."""

    title: str
    duration_minutes: int
    priority: str = "medium"
    frequency: str = "once"            # "once" | "daily" | "weekly"
    time: Optional[str] = None         # fixed "HH:MM"; None = flexible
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
            self.time = from_minutes(to_minutes(self.time))
        self.due_date = _as_date(self.due_date)

    # -- derived values ----------------------------------------------------
    def priority_score(self) -> int:
        """Return 3/2/1 for high/medium/low (bad values are rejected at creation)."""
        return PRIORITY_SCORES[self.priority]

    def fits_in(self, minutes_left: int) -> bool:
        """Return True if this task can still be scheduled in the time remaining."""
        return self.duration_minutes <= minutes_left

    def window(self) -> Optional[tuple[int, int]]:
        """(start, end) in minutes after midnight, or None for flexible tasks."""
        if self.time is None:
            return None
        start = to_minutes(self.time)
        return start, start + self.duration_minutes

    # -- behaviour ---------------------------------------------------------
    def mark_complete(self) -> Optional["CareTask"]:
        """Mark done; for daily/weekly tasks return the next occurrence (else None)."""
        if self.completed:
            return None          # completing twice must not spawn two follow-ups
        self.completed = True
        step = RECURRENCE_STEP.get(self.frequency)
        if step is None:
            return None
        return CareTask(self.title, self.duration_minutes, self.priority, self.frequency,
                        time=self.time, due_date=self.due_date + step, pet_name=self.pet_name)

    # -- persistence -------------------------------------------------------
    def to_dict(self) -> dict:
        """JSON-safe dict of this task (dates as ISO strings)."""
        return {"title": self.title, "duration_minutes": self.duration_minutes,
                "priority": self.priority, "frequency": self.frequency, "time": self.time,
                "due_date": self.due_date.isoformat(), "completed": self.completed}

    @classmethod
    def from_dict(cls, data: dict) -> "CareTask":
        """Rebuild a task from to_dict() output (validation runs again)."""
        return cls(**data)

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
        self.day_start = from_minutes(to_minutes(day_start))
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

    # -- persistence -------------------------------------------------------
    def to_dict(self) -> dict:
        """JSON-safe snapshot of the owner, their pets and every task."""
        return {
            "name": self.name, "available_minutes": self.available_minutes,
            "day_start": self.day_start,
            "pets": [{"name": p.name, "species": p.species, "breed": p.breed,
                      "tasks": [t.to_dict() for t in p.tasks]} for p in self.pets],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Owner":
        """Rebuild an Owner (with pets and tasks) from to_dict() output."""
        owner = cls(data["name"], data["available_minutes"], data["day_start"])
        for p in data.get("pets", []):
            pet = owner.add_pet(Pet(p["name"], p["species"], p.get("breed", "")))
            for t in p.get("tasks", []):
                pet.add_task(CareTask.from_dict(t))
        return owner

    def save_to_json(self, path: str = "data.json") -> None:
        """Write this owner's data to a JSON file."""
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load_from_json(cls, path: str = "data.json") -> "Owner":
        """Load an owner previously written by save_to_json()."""
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    def __repr__(self) -> str:
        return f"Owner({self.name!r}, {self.available_minutes} min)"


# --------------------------------------------------------------------------- #
# Scheduler — the "brain"
# --------------------------------------------------------------------------- #
class Scheduler:
    """Retrieves, organizes and manages tasks across all of an owner's pets."""

    def __init__(self, owner: Owner) -> None:
        self.owner = owner

    # -- filtering ---------------------------------------------------------
    def filter_tasks(self, pet_name: Optional[str] = None, completed: Optional[bool] = None,
                     day: date | str | None = None) -> list[CareTask]:
        """Tasks matching every given filter; a filter left as None matches anything."""
        day = _as_date(day) if day is not None else None
        return [
            t for t in self.owner.all_tasks()
            if (pet_name is None or t.pet_name.lower() == pet_name.lower())
            and (completed is None or t.completed == completed)
            and (day is None or t.due_date == day)
        ]

    def todays_tasks(self, day: date | str | None = None) -> list[CareTask]:
        """Pending tasks due on the given day (default today), in time order."""
        return self.sort_by_time(self.filter_tasks(completed=False, day=day or date.today()))

    # -- sorting -----------------------------------------------------------
    @staticmethod
    def sort_by_time(tasks: list[CareTask]) -> list[CareTask]:
        """Chronological by date then "HH:MM"; flexible (untimed) tasks go last.

        Times are normalized to zero-padded "HH:MM", so plain string
        comparison is already chronological — no parsing needed in the key.
        """
        return sorted(tasks, key=lambda t: (t.due_date, t.time is None, t.time or ""))

    @staticmethod
    def sort_by_priority(tasks: list[CareTask]) -> list[CareTask]:
        """High → low priority; ties broken by time, then shorter tasks first."""
        return sorted(tasks, key=lambda t: (-t.priority_score(), t.time is None,
                                            t.time or "", t.duration_minutes))

    # -- conflicts ---------------------------------------------------------
    @staticmethod
    def detect_conflicts(tasks: list[CareTask]) -> list[str]:
        """Warn about pending timed tasks on the same day whose windows overlap.

        Applies across pets too: one owner can't do two things at once.
        Returns warning strings instead of raising, so callers can just show them.
        Sorted sweep: each task is compared only with later tasks that start
        before it ends, so the cost is about O(n log n) for typical days.
        """
        timed = sorted((t for t in tasks if t.time is not None and not t.completed),
                       key=lambda t: (t.due_date, t.time))
        warnings = []
        for i, a in enumerate(timed):
            a_start, a_end = a.window()
            for b in timed[i + 1:]:
                b_start, _ = b.window()
                if b.due_date != a.due_date or b_start >= a_end:
                    break
                who = f"both for {a.pet_name}" if a.pet_name == b.pet_name else f"{a.pet_name} and {b.pet_name}"
                warnings.append(
                    f"⚠️ {a.title} ({a.time}–{from_minutes(a_end)}) overlaps "
                    f"{b.title} ({b.time}–{from_minutes(b.window()[1])}) — {who}, on {a.due_date}"
                )
        return warnings

    # -- recurrence --------------------------------------------------------
    def mark_task_complete(self, task: CareTask) -> Optional[CareTask]:
        """Complete a task; for daily/weekly ones, add the next occurrence to its pet."""
        next_task = task.mark_complete()
        if next_task is not None:
            pet = self.owner.get_pet(task.pet_name)
            if pet is not None:
                pet.add_task(next_task)
        return next_task

    # -- free time ---------------------------------------------------------
    @staticmethod
    def find_next_slot(busy: list[tuple[int, int]], duration: int, earliest: int) -> Optional[int]:
        """Earliest start >= `earliest` where `duration` minutes fit between busy
        (start, end) windows and before midnight; None if there is no gap."""
        cursor = earliest
        for start, end in sorted(busy):
            if end <= cursor:
                continue
            if start - cursor >= duration:
                return cursor
            cursor = max(cursor, end)
        return cursor if cursor + duration <= MINUTES_PER_DAY else None


# --------------------------------------------------------------------------- #
# DailyPlan
# --------------------------------------------------------------------------- #
class DailyPlan:
    """Builds and explains one day's plan within the owner's time budget."""

    def __init__(self, owner: Owner, date: date | str) -> None:
        self.owner = owner
        self.date = _as_date(date)
        # Each entry is a (start_time, CareTask) pair, e.g. ("08:00", task).
        self.entries: list[tuple[str, CareTask]] = []
        self.skipped: list[CareTask] = []
        self.warnings: list[str] = []
        self.reasons: dict[int, str] = {}   # id(task) -> why it was scheduled/skipped

    def _skip(self, task: CareTask, reason: str) -> None:
        """Record a task as skipped along with the reason."""
        self.skipped.append(task)
        self.reasons[id(task)] = reason

    def build(self) -> list[tuple[str, CareTask]]:
        """Choose tasks by priority within the budget, then give each a start time.

        1. Select: walk today's pending tasks high → low priority and keep those
           that fit the remaining minutes (greedy).
        2. Place: fixed-time tasks keep their time; flexible tasks go in the
           earliest free gap at or after day_start (Scheduler.find_next_slot).
        3. Warn about any overlapping fixed-time tasks instead of dropping them.
        """
        self.entries, self.skipped, self.warnings, self.reasons = [], [], [], {}
        scheduler = Scheduler(self.owner)
        candidates = scheduler.sort_by_priority(scheduler.filter_tasks(completed=False, day=self.date))

        # 1. Select within the time budget.
        minutes_left = self.owner.available_minutes
        chosen = []
        for task in candidates:
            if task.fits_in(minutes_left):
                chosen.append(task)
                minutes_left -= task.duration_minutes
            else:
                self._skip(task, f"needs {task.duration_minutes} min but only "
                                 f"{minutes_left} min of your budget was left")

        # 2. Place fixed-time tasks first so flexible ones can work around them.
        busy: list[tuple[int, int]] = []
        for task in chosen:
            if task.time is None:
                continue
            start, end = task.window()
            if end > MINUTES_PER_DAY:
                self._skip(task, "would run past midnight")
                continue
            busy.append((start, end))
            self.entries.append((task.time, task))
            self.reasons[id(task)] = f"{task.priority} priority, fixed at {task.time}"

        earliest = to_minutes(self.owner.day_start)
        for task in chosen:
            if task.time is not None:
                continue
            slot = scheduler.find_next_slot(busy, task.duration_minutes, earliest)
            if slot is None:
                self._skip(task, "no free gap left before midnight")
                continue
            busy.append((slot, slot + task.duration_minutes))
            self.entries.append((from_minutes(slot), task))
            self.reasons[id(task)] = f"{task.priority} priority, flexible — first free slot"

        self.entries.sort(key=lambda entry: entry[0])
        self.warnings = scheduler.detect_conflicts([t for _, t in self.entries])
        return self.entries

    def total_minutes(self) -> int:
        """Summed duration of scheduled tasks (never more than the budget)."""
        return sum(task.duration_minutes for _, task in self.entries)

    def explain(self) -> str:
        """Readable account of why each task was scheduled or skipped."""
        lines = [f"Plan for {self.owner.name} on {self.date} "
                 f"({self.total_minutes()}/{self.owner.available_minutes} min used)"]
        for start, task in self.entries:
            end = from_minutes(to_minutes(start) + task.duration_minutes)
            lines.append(f"  ✓ {start}–{end} {task.pet_name}: {task.title} — {self.reasons[id(task)]}")
        for task in self.skipped:
            lines.append(f"  ✗ {task.pet_name}: {task.title} — skipped, {self.reasons[id(task)]}")
        lines.extend(f"  {w}" for w in self.warnings)
        return "\n".join(lines)

    def __repr__(self) -> str:
        return (
            f"DailyPlan({self.owner.name!r}, '{self.date}', "
            f"{len(self.entries)} scheduled, {len(self.skipped)} skipped)"
        )
