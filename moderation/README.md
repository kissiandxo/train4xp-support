# Moderate the Train4XP lift leaderboard

[Public top three](../leaderboard.json) · [Current verified public records](approved.json) · [Prepare a public change](https://kissiandxo.github.io/train4xp-support/moderation/review.html) · [Run the moderation workflow](https://github.com/kissiandxo/train4xp-support/actions/workflows/verified-lifts.yml)

## Review an email on iPhone

1. Open the opted-in submission in the Train4XP support mailbox. Verify that the athlete consents to public display of a pseudonymous result. Check the lift, total measured load including equipment in kilograms, and one unassisted completed repetition. For squat, verify depth and standing completion. For bench press, verify controlled descent and lockout. For deadlift, verify a lift from the floor to lockout. Verify by personally witnessing the lift or inspecting an existing credible meet result. Do not ask for or accept photo or video proof by email. Handle unsolicited attachments under the published deletion policy and exclude them from the review. Keep meet references private. Leave the claim pending if the athlete, weight or completion cannot be established. Do not ask anyone to attempt a heavier lift.
2. Match the athlete with previous verified submissions privately. A matching alias or app-generated claimant ID alone cannot establish identity. For a returning athlete, use their existing public athlete UUID. For a newly verified person, choose **Generate for a new verified person**. Keep any mapping to an individual, the original receipt and an internal note of the verification method in the private support process. Choose an invented alias of 2–24 characters using letters, digits, spaces, hyphens or underscores, starting with a letter. Decline identifying, impersonating, abusive, discriminatory, promotional or contact-bearing aliases. Obtain consent for changes to public attribution.
3. Open **Prepare a public change** in Safari. Choose **approve**, paste the JSON receipt from the email and fill in the public athlete UUID. The tool runs on-device, has no network connections or persistent storage, and derives the same public record ID each time it handles the same submission UUID. It omits the private claimant ID, receipt UUID, email, dates of activity and evidence from its output.
4. Review and copy the generated public JSON. In the moderation workflow, tap **Run workflow**, choose **main**, and paste only that public change. Every dispatch field can become public. The job verifies the initiator and rerun user hold the repository's Maintain or Admin role. It checks record versions, commits the public change, refreshes the Pages site and checks the live feed. Confirm the run finishes with **Current approved leaderboard verified on Pages**.

## Correct or withdraw

Find the current public record ID and revision in the verified public records. Choose **correct** or **remove** in the tool. A correction accepts the complete replacement public values and keeps the initial approval timestamp for tie breaking. Read the current revision again before resubmitting if another moderator changed it. To withdraw all results for an athlete, remove each of their active approved records. Removed public IDs remain as tombstones so a delayed approval cannot restore a withdrawn claim. Previous public Git revisions and independent copies can retain formerly published results.

## Verify the live standings

Run the same workflow on **main** with `{"action":"verify"}`. This checks the moderator permissions, committed ledger, derived top three and live Pages response without altering an athlete’s record. It can refresh a stale Pages deployment.

## Standings and retries

The feed contains each lift's best three distinct verified athletes. Rank uses the athlete's heaviest active single, then the earliest approval of that result, then the public athlete UUID. Each record carries the approved alias for that performance. Two people with similar names are independent. If the same person submits under a new name or device, reuse the original public athlete UUID. Removing or correcting a result also recalculates runners-up from all current verified records.

The repository starts with an empty ledger and three empty arrays. The app reads unsigned public JSON over HTTPS. It cannot publish to the ledger. The workflow uses non-force pushes, re-reads the latest revision after a concurrent update and checks the expected version on corrections and removals. A repeated approval, correction or removal is safe when the requested change already applies. For a transient publication failure, run the same public input again. Check the live feed when a job is interrupted after committing.

Only reviewed, publishable fields belong in this repository. Never upload a proof file, personal name, receipt, contact information or a pending submission. Operational accounts must protect write access to `main` and the workflow files under the repository's branch protection policy.
