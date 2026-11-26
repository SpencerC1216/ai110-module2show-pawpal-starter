# PawPal+ Project Reflection

## 1. System Design

**a. Initial design**

- Briefly describe your initial UML design.




- What classes did you include, and what responsibilities did you assign to each?

My initial UML design includes the 4 classes of DailyPlan, Owner, Pet and CareTask. With the DailyPlan we can see the cost and effort of each task. Pet stores the pet's name, species and breed, and list of tasks. Care Task uses duration as the cost and has a prority score to sort tasks. DailyPlan takes the Owner and a day for a schedule. It sorts by priority and tasks can be skipped if it can't be scheduled in 

**b. Design changes**

- Did your design change during implementation?

Yes.

- If yes, describe at least one change and why you made it.

I added a **Scheduler** class. My first design had DailyPlan doing all the scheduling. Once I needed sorting, filtering, conflict checks and recurring tasks, putting it all in DailyPlan would have made one huge method, and the Streamlit app couldn't reuse those pieces. Now Scheduler handles those jobs, and DailyPlan just builds the day's plan. I also changed `recurring: bool` to `frequency` ("once", "daily", "weekly") because a yes/no flag couldn't tell a daily feeding from a weekly grooming. And I added `pet_name` to CareTask, so a task still knows which pet it belongs to after all the tasks are merged into one list.

---

## 2. Scheduling Logic and Tradeoffs

**a. Constraints and priorities**

- What constraints does your scheduler consider (for example: time, priority, preferences)?

The owner's available minutes for the day, each task's priority (high, medium or low), any fixed time a task has (like a 7:30 pill), and when the owner's day starts. It also won't schedule anything past midnight.

- How did you decide which constraints mattered most?

Time and priority matter most because the scenario is about a busy owner who doesn't have time for everything. When time runs out, the app should drop a puzzle toy before it drops medication. Fixed times come next because things like vet appointments can't move. Tasks without a set time are the most flexible, so they fill in whatever gaps are left.

**b. Tradeoffs**

- Describe one tradeoff your scheduler makes.

The scheduler is greedy. It goes through tasks from highest to lowest priority and keeps each one that still fits, without going back to try other combinations. In my demo with 100 minutes, the 30-minute evening walk got skipped when only 25 minutes were left, but a 20-minute task after it still fit. It also only warns about overlapping tasks instead of moving them.

- Why is that tradeoff reasonable for this scenario?

It makes sure the most important tasks always get scheduled first, and every decision is easy to explain ("needs 30 min but only 25 were left"). Finding the perfect combination would be a lot more complicated and harder to explain to an owner. For conflicts, the owner knows better than the app which task can be moved.

---

## 3. AI Collaboration

**a. How you used AI**

- How did you use AI tools during this project (for example: design brainstorming, debugging, refactoring)?

For the design brainstorming with the UML diagram. I wasn't very sure what to include or how to format it, but Claude helped show what it should look like. After that I used it to build each phase (the classes, the CLI demo, the Streamlit app, the sorting and conflict logic), to write tests, and to fill in the README.

- What kinds of prompts or questions were most helpful?

The most helpful prompt was me asking questions around the UML diagram would be implemented into the code

**b. Judgment and verification**

- Describe one moment where you did not accept an AI suggestion as-is.

At the start, Claude made its own design with a `Task` class and a `Scheduler` class. I already had my own diagram with CareTask and DailyPlan, so I gave it my diagram to look at

- How did you evaluate or verify what the AI suggested?

I ran `python main.py` and `python -m pytest` after each phase to make sure everything worked, and I clicked through the Streamlit app. Running the code caught a real bug: the "Complete" button showed a success message but didn't actually mark the task as done, because Streamlit gives back a copy of the task you pick instead of the original.

---

## 4. Testing and Verification

**a. What you tested**

- What behaviors did you test?

Sorting tasks by time, sorting by priority, filtering by pet and by done or not done, recurring tasks (daily adds tomorrow's, weekly adds next week's), conflict detection for tasks at the same or overlapping times, the daily plan staying within the time budget, bad input like "lunch" as a time, and saving and loading the data file. That's 29 tests in total.

- Why were these tests important?

These are the main things the app promises the owner. If sorting or the time budget broke, the plan would just be wrong without any error showing up. Edge cases like a pet with no tasks or two tasks back to back are where bugs usually hide.

**b. Confidence**

- How confident are you that your scheduler works correctly?

4 out of 5. All 29 tests pass, but the Streamlit app was only tested by hand, not with automated tests.

- What edge cases would you test next if you had more time?

A task with a set time that runs past midnight, a time budget of 0, lots of tasks at once, and loading a `data.json` file that's been broken or edited by hand.

---

## 5. Reflection

**a. What went well**

- What part of this project are you most satisfied with?

Building the logic first and testing it in the terminal before touching the UI. By the time I connected Streamlit, everything already worked in `main.py` and in the tests. I also like that the plan explains why it skipped a task instead of just leaving it out.

**b. What you would improve**

- If you had another iteration, what would you improve or redesign?

I'd let the owner fix a conflict right in the app, like a button to move a task to the next free time slot, instead of only showing a warning. I'd also add a way to edit or delete tasks in the app.

**c. Key takeaway**

- What is one important thing you learned about designing systems or working with AI on this project?

AI can write code really fast, but it doesn't know what design I want or whether the code actually works. I had to give it my own diagram and files to keep the design mine, and running the code was what caught bugs that looked fine when I just read them. Being the "lead architect" means making the decisions and checking the work, not just accepting whatever the AI gives you.