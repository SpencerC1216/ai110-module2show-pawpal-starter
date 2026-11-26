# PawPal+ (Module 2 Project)

You are building **PawPal+**, a Streamlit app that helps a pet owner plan care tasks for their pet.

## Scenario

A busy pet owner needs help staying consistent with pet care. They want an assistant that can:

- Track pet care tasks (walks, feeding, meds, enrichment, grooming, etc.)
- Consider constraints (time available, priority, owner preferences)
- Produce a daily plan and explain why it chose that plan

Your job is to design the system first (UML), then implement the logic in Python, then connect it to the Streamlit UI.

## What you will build

Your final app should:

- Let a user enter basic owner + pet info
- Let a user add/edit tasks (duration + priority at minimum)
- Generate a daily schedule/plan based on constraints and priorities
- Display the plan clearly (and ideally explain the reasoning)
- Include tests for the most important scheduling behaviors

## Getting started

### Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Suggested workflow

1. Read the scenario carefully and identify requirements and edge cases.
2. Draft a UML diagram (classes, attributes, methods, relationships).
3. Convert UML into Python class stubs (no logic yet).
4. Implement scheduling logic in small increments.
5. Add tests to verify key behaviors.
6. Connect your logic to the Streamlit UI in `app.py`.
7. Refine UML so it matches what you actually built.

## 🖥️ Sample Output

Paste a sample of your app's CLI or Streamlit output here so a reader can see what a generated plan looks like:

```
# e.g.:
# Daily plan for Biscuit (Golden Retriever):
#   08:00 — Morning walk (30 min) [priority: high]
#   09:00 — Feeding (10 min) [priority: high]
#   ...
```

## 🧪 Testing PawPal+

```bash
# Run the full test suite:
pytest

# Run with coverage:
pytest --cov
```

Sample test output:

```
# Paste your pytest output here
```

## 📐 Smarter Scheduling

> Fill in once you've implemented scheduling logic.

| Feature | Method(s) | Notes |
|---------|-----------|-------|
| Task sorting | | e.g., by priority, duration |
| Filtering | | e.g., skip tasks if time runs out |
| Conflict handling | | e.g., overlapping time slots |
| Recurring tasks | | e.g., daily vs. weekly |

## 📸 Demo Walkthrough

Start the app with `streamlit run app.py`. It has a sidebar for the owner and three tabs: **🐾 Pets**, **📋 Tasks** and **🗓️ Today's plan**.

1. **Set up the owner (sidebar).** Enter your name, how many minutes you have for pet care today (for example, 100), and when your day starts (for example, 07:00). Click **Save** to write everything to `data.json`. The next time the app opens, your pets and tasks load automatically.
2. **Add pets (🐾 Pets tab).** Add "Mochi" (dog, Shiba Inu) and "Luna" (cat). Each pet gets a card showing how many tasks it still has to do. Adding a second pet with the same name shows an error.
3. **Add tasks (📋 Tasks tab).** Choose a pet, then enter a task name, minutes, priority, how often it repeats, a date, and an optional time. Examples:
   - Mochi: *Breakfast*, 10 min, high, daily, 07:30
   - Luna: *Thyroid pill*, 5 min, high, daily, 07:30
   - Mochi: *Puzzle toy*, 20 min, medium, no time (flexible)

   An invalid time such as "noon" shows a clear error instead of crashing.
4. **Sort and filter.** The task table can be filtered by pet and by **To do / Done / All**, and sorted by **Time** or **Priority**. Breakfast and Thyroid pill both start at 07:30, so a yellow ⚠️ warning appears above the table naming both tasks and suggesting you move one.
5. **Complete a task.** Pick *Breakfast* under **Mark a task done** and click **✅ Complete**. It changes to ✅ done, and a message confirms that tomorrow's Breakfast was added automatically, because the task repeats daily.
6. **See today's plan (🗓️ Today's plan tab).**
   - **Summary:** at the top are the number of tasks scheduled, the minutes used out of your budget (with a progress bar), and the number skipped.
   - **Timed plan:** tasks with a set time keep it, and flexible tasks go in the first free gap. Each row has a **Why** column explaining the choice.
   - **Skipped and conflicting tasks:** skipped tasks are listed with a reason, such as "⏭️ Skipped Evening walk — needs 30 min but only 25 min of your budget was left." Overlapping fixed tasks show a warning.
   - **Full explanation** expands to show the whole plan as text.

### Scheduler behaviors shown

- **Sorting by time:** `Scheduler.sort_by_time()` lists tasks in clock order, with flexible tasks last. Switching to **Priority** uses `sort_by_priority()` (high to low, then by time).
- **Filtering:** `Scheduler.filter_tasks()` filters by pet, done/to-do and date.
- **Conflict warnings:** `Scheduler.detect_conflicts()` flags overlapping time windows, for the same pet or across pets. It shows a warning and never crashes.
- **Recurring tasks:** `Scheduler.mark_task_complete()` adds the next daily task (+1 day) or weekly task (+7 days).
- **Budget and free slots:** `DailyPlan.build()` lets high-priority tasks claim minutes first. `Scheduler.find_next_slot()` places flexible tasks around fixed ones.

### CLI demo (`python main.py`)

```
━━ 🐾 Today's Schedule — Thursday Nov 26 (sorted by time)
  Date       Time   Pet    Task             Min  Pri  Repeats  Done
  2026-11-26 07:30  Mochi  Breakfast         10  🔴   daily    ⬜
  2026-11-26 07:30  Luna   Thyroid pill       5  🔴   daily    ⬜
  2026-11-26 14:00  Luna   Vet visit         60  🔴   once     ⬜
  2026-11-26 18:00  Mochi  Evening walk      30  🟡   daily    ⬜
  2026-11-26 19:00  Luna   Brush coat        15  🟢   weekly   ⬜
  2026-11-26 any    Mochi  Puzzle toy        20  🟡   once     ⬜

━━ Conflict check ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ⚠️ Breakfast (07:30–07:40) overlaps Thyroid pill (07:30–07:35) — Mochi and Luna, on 2026-11-26

━━ Daily plan (100-minute budget) ━━━━━━━━━━━━━━━━━━━━
Plan for Jordan on 2026-11-26 (95/100 min used)
  ✓ 07:00–07:20 Mochi: Puzzle toy — medium priority, flexible — first free slot
  ✓ 07:30–07:35 Luna: Thyroid pill — high priority, fixed at 07:30
  ✓ 07:30–07:40 Mochi: Breakfast — high priority, fixed at 07:30
  ✓ 14:00–15:00 Luna: Vet visit — high priority, fixed at 14:00
  ✗ Mochi: Evening walk — skipped, needs 30 min but only 25 min of your budget was left
  ✗ Luna: Brush coat — skipped, needs 15 min but only 5 min of your budget was left
  ⚠️ Thyroid pill (07:30–07:35) overlaps Breakfast (07:30–07:40) — Luna and Mochi, on 2026-11-26

━━ Complete Breakfast + Brush coat → recurrence ━━━━━━
  Done: Breakfast. Next: Breakfast on 2026-11-27 at 07:30
  Done: Brush coat. Next: Brush coat on 2026-12-03 at 19:00
```
