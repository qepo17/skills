---
name: solve-problem
description: Compare independent designs from subagents, recommend an approach, and get the user's decision before implementation. Use when the user asks for design options or a development task has a consequential design choice that existing requirements and code leave open.
---

# Solve problem

The current agent owns the recommendation. The user chooses the design.

1. **Frame the decision.** Identify what the choice will change, which parts of the task depend on it, and what would make one design preferable. Read the relevant code, contracts, tests, and settled decisions. Preserve the user's requirements in their own words and label assumptions.
2. **Commission independent proposals.** Spawn two read-only design subagents in parallel when the runtime supports it. Give both the same decision, requirements, evidence, and criteria. Give each a different design question to explore, such as how far the existing implementation can stretch or what a different algorithm would buy. Let each challenge its premise. Ask for a concrete design, affected interfaces, the strongest drawback, and a check that would show whether it works. Keep the other proposal out of each brief. If delegation is unavailable, compare alternatives directly and disclose that limitation.
3. **Make the recommendation.** Check the proposals' decisive claims against the code and the user's priorities. Combine equivalent proposals and explain when the evidence rules an option out. Present the viable options side by side, name your preferred one, and explain the tradeoff that decided it. Identify any assumption that would change your choice and how to check it.
4. **Ask for the decision.** Invite the user to accept the recommendation, choose another option, or revise a constraint. Wait for their answer before starting work that depends on the choice. If they revise a constraint, update the comparison. Once they choose, return the selected design and its implications to the calling workflow. A standalone design request ends with that decision.
