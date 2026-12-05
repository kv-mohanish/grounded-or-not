# Take-home: Grounded or not

About 60 min. A lot of this job is telling a good model answer from a confident wrong one. This is a small version of that.

A support team's AI assistant answers customers from a policy document. Sometimes it adds things the policy never says.

Build a small checker: give it a reference document and an AI answer, and it says which parts of the answer the document supports and which it doesn't.

## The core (all we need)
- A function or CLI that takes a reference text and an answer, and returns a verdict for each claim
- Three example cases you wrote yourself: one supported, one not, one in between
- A test or two that runs them

## Stretches (optional)
- Flag required facts the answer left out
- More cases: contradicts the reference, off topic
- A short note on where your checker gets it wrong

## Good to know
- No paid API is needed; simple deterministic checks are fine
- Any language
- The core is all we need. Skipping the stretches does not count against you.
- Use Codex to build it. If you're unsure where to start, ask it to read the brief and propose a plan, then push back on the plan.
- Aim for about an hour. If you get stuck or run out of time, submit what you have and tell us where you stopped.
- Put it in a public Git repository, with no secrets or employer code in it.

## A good submission
- It runs with one command
- It has a test or two
- We can follow what you did
- You tell us one thing you'd change

## What we read for
- Does it run?
- Can we follow it?
- Did you check your own work?
- Can you tell us what you'd do differently?