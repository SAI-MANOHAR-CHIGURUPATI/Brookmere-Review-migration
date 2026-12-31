Subject: Re: Reviews after the pipeline upgrade

Thanks for raising this. The team can upgrade the pipeline again without starting the reviews over.

I can't promise that every review will carry over automatically. Some claims change between versions: a report is corrected, a cause is ruled out, or one claim is split in two. Copying an old approval onto a changed claim could put an engineer's name on something they never agreed to.

Here is what the tool does instead:

- When a claim means the same thing, the review carries over automatically, with a note explaining why. An engineer can undo it.
- When a claim changed or the match is unclear, it goes to a short queue that shows the old claim, the new claim and the reason.
- Reviews never move between regions, and the tool can run by itself after each upgrade.

On this upgrade, 238 of the 271 reviews carry over automatically. Engineers get 30 items to check, and 4 reviews have no matching claim in the new version.

If the queue is still too large, the best fix is upstream: publish renamed fields as a list and keep claim wording stable between versions.
