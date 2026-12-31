Brookmere Water is a fictional utility. An AI pipeline reads its failure reports, work orders and field-crew chat, and extracts claims such as "pump P-12 failed because the seal wore out". Engineers then confirm or reject each claim. Each claim's id is a hash of its content and the pipeline version, so whenever the team improves the pipeline, every claim gets a new id and the engineers' reviews no longer attach to anything. Re-reviewing everything takes the engineers days, so the team has stopped improving the pipeline.

You get:

- 161 source documents, in two regions (Rheinland and Konkan). Failure reports and work orders are formal. Crew chat is short and informal, with typos and shorthand. Some documents were edited between pipeline runs.
- An asset register and a list of asset renames.
- 328 claims from pipeline version 1, with 271 engineer reviews.
- 371 claims from pipeline version 2, and a changelog of what version 2 changed.
- 40 hand-labelled examples of which version 1 claim corresponds to which version 2 claim.
- A message from the product owner.

Build a tool that carries the version 1 reviews over to the version 2 claims, writing the output format given in the pack's README. It must meet these needs:

1. A wrong carry is worse than a lost review. Carrying a "confirmed" onto a claim that now means something different is the worst outcome. Losing a review only costs an engineer's time.
2. Anything uncertain goes to a person. Instead of guessing, the tool sends uncertain matches to a short queue, with the reason for each. Keep the queue as small as safety allows.
3. Every carried review explains itself. Each carried review records why it was carried and which evidence supports it, and an engineer can undo it.
4. The regions stay apart. A review never crosses from one region to the other.
5. Reruns change nothing. Running the tool twice on the same input gives the same result and applies nothing twice. A run that stops halfway can be restarted safely.
6. Other software can call it. The utility's pipeline should be able to run the tool automatically after each release.
7. You can show it works. Report how often reviews are carried correctly, carried wrongly and lost, and how big the queue is, plus the cost and time per 1,000 claims. If anything in your tool is non-deterministic, repeat runs enough times to trust the numbers.

You do not need any model. If you use one, it can be any hosted or local model. Everything has to run on an ordinary laptop, with no paid service or special hardware. We judge whether your spending fits your results, not how much you spent.

There will be a pipeline version 3. In the live session we hand you its files, in the same layout, and you run your tool on them. Reviews must then carry from version 1 through version 2 to version 3.

**Candidate instructions**

**Timebox.** You have 48 hours from receiving the pack. Report your real hours. A working core with honest gaps beats a wide tool that nobody has checked.

**Deliverables.**

- A git repository with its full history, not squashed. Name the agent session in each commit message.
- A README that runs the tool from a clean clone with one command, and states any model and hardware it needs.
- Your evaluation and its raw results, your decision note and your reply to the product owner.
- A one-page decision note: your main choices, what you rejected, and a ranked list of risks.
- Your packaged agent setup (instructions, skills, commands, hooks, tool servers), so another engineer can install it.
- `traces/`, containing **every agent session** from this task.

**Session traces are the one hard requirement.** Send every session you had with any coding agent or chat model about this task, from the first time you read the brief to presentation prep. Include child and sub-agent sessions, every tool call and every tool result, unedited and in each tool's native format.

- **Check retention first.** Some tools delete old sessions after a few weeks.
- **Work in a clean profile.** Use a fresh user profile so the traces carry no unrelated personal data.
- **List every file.** Add `traces/MANIFEST.csv` with path, tool and version, session ID, start time, end time and SHA-256.
- **Redact only with a script.** If you must remove a secret, run a script that replaces it with `[REDACTED]`, commit the script, and list each redaction.
- **Declare offline work.** List any work done outside a recorded session in `traces/OFFLINE.md`.

An undeclared missing session fails the submission. Indium's agents analyse the traces, and Indium deletes them 90 days after the hiring decision.

attached the pack to be sent along with the Task Brief. 

Please finish the work and return within 48 hrs following the candidate instructions.

The presentation will happen in the following format for 60 mins with Kaushik and [@Arun Kumar Sasidharan](mailto:arunkumar.sasidharan@indium.tech). You must have your laptop with the tool ready to run.

**Presentation (60 minutes).**

|                         |      |                                                                                                                       |
| ----------------------- | ---- | --------------------------------------------------------------------------------------------------------------------- |
| Segment                 | Mins | Content                                                                                                               |
| Live Run                | 15   | We run your tool on a hidden labelled set you have not seen. Then we hand you pipeline version 3 and you run it again |
| Design and verification | 15   | Your choices, your numbers, and what you could not verify                                                             |
| Process                 | 10   | Walk us through your traces, including one time an agent was wrong and how you caught it                              |
| Probes                  | 20   | Our questions, plus faults we inject into the input                                                                   |

 

Forward any questions from candidate to me, and send my answer to them unchanged.