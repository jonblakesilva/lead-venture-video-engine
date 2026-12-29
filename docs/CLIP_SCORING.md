# Scoring clips
For the agent or person choosing clips. Weights adapted from claude-shorts by Daniel Agrici (MIT). Score each from 0 to 100 using the transcript, then combine. This ranks clips against each other. It does not predict views.

| Part | Weight | High score | Low score |
| --- | --- | --- | --- |
| Hook | 30% | A bold claim, a number or a clear problem in the first three seconds | "So today I want to talk about" |
| Stands alone | 25% | Full idea with a start and an end | "As I said earlier", or "he" with no name |
| Emotion | 20% | Strong opinion, surprise, humor or an honest failure | Flat list of facts |
| Useful per second | 15% | Exact steps, a script or a real number | "Work harder, stay consistent" |
| Payoff | 10% | Ends on the answer, a punchline or a next step | Stops mid-thought |

Aim for 15 to 55 seconds. Skip anything under 60. Do not pick five clips on the same point. Check `ending` and `opening` in the plan from clip_candidates.py first: a clip marked complete: false needs a later end time.

On-screen hook text should add to the first spoken line, not repeat it. Never invent a claim the speaker did not make. Hook formulas: `python scripts/hooks.py formulas`.
