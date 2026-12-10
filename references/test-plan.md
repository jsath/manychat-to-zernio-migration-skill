# Test plan

Run this on the pilot keyword right after its switch-over, then the short version on each later batch. Every test comment or DM is an external action: get the owner's yes first (gate G5), and agree which accounts post them. The owner or a teammate posts from their own accounts. An agent does not post from an account it was not given for this purpose.

None of these tests had been run when this skill was written. They are the checks that turn the **Test first** items into facts for your account.

## Before testing

- [ ] The keyword shows as stopped in ManyChat.
- [ ] The Zernio automation reads back as active.
- [ ] `python3 scripts/keyword_collisions.py inventory.json --zernio <read-backs>` reports no LIVE IN BOTH.
- [ ] You have the exact expected text for each step from the inventory.

## Tests

| # | Test | How | Pass when |
|---|---|---|---|
| 1 | Non-follower comment | From an account that does not follow the brand and has never messaged it, comment the keyword on a post the automation covers | A public reply appears (one of the stored lines). A DM arrives, probably in Message Requests, with the opening text and the confirm button. Tapping it delivers the link message |
| 2 | Follower comment | From an account that follows the brand, comment the keyword on a different post | Same sequence, in the main inbox |
| 3 | Lowercase keyword | Comment the keyword in a case that is not in the keyword list (for example `guide` when only `GUIDE` is stored), from an account not used in tests 1 and 2 | Tells you whether matching ignores case. If it does not fire, keep every case variant in the list, as ManyChat had them |
| 4 | Tracking parameters | Tap the link button from test 1 or 2 | The destination page opens and the address bar still shows every parameter from the inventory URL (`utm_source`, `utm_medium`, `utm_campaign` and any others) |
| 5 | Tag | After the click in test 4, look up the test contact in Zernio | The `clickTag` tag is on the contact |
| 6 | Word boundary | Comment a longer word that contains the keyword (for example `guidelines` for `guide`) | No reply when the automation uses `matchMode: "word"` |
| 7 | DM keyword | Send the DM keyword to the brand account from a test account | The workflow's message arrives with its button or link |
| 8 | TikTok DM keyword, if migrated | DM the keyword to the TikTok account from another TikTok account | The text reply arrives |
| 9 | Repeat | Comment the same keyword again from the account used in test 1 | With `repeatPolicy` `once`, no second DM. The log row says skipped |

Use a fresh account for test 1 where possible. Meta reveals the follow relationship only for people who have messaged the account, and an account that has chatted with the brand before does not behave like a new commenter.

Ask for a screenshot of each step and compare the text against the inventory, character for character.

## Logs to check after the tests

- Comment automation logs (`comment_automations_list_comment_automation_logs`): one row per test comment. `status` is `sent`, not `failed`, `skipped` or `gated`. `gateButtonStatus` shows the tap. `clickCount` rose after test 4.
- Workflow runs (`workflows_list_workflow_executions`) for tests 7 and 8: a run that completed.
- Any `409 not_thread_owner`: stop and go to `troubleshooting.md`.
- ManyChat: the stopped flow's run count did not move during the tests.

## Reading the result of test 1

| What happened | Meaning | Next step |
|---|---|---|
| Opening DM arrived with its button, tap delivered the link | The confirm button reaches non-followers on this account | Keep the build. Record the result |
| No DM, and the log row shows Instagram refused the private reply | The button was refused and that comment's single private reply is spent | Pause the keyword, rebuild with the plain-text opener (`feature-map.md` section 5), get the owner's wording, test again with a new comment |
| Public reply but no DM, log row `skipped` or `gated` | An audience rule, dedupe or repeat rule held it back | Read the `error` field on the row |
| Nothing at all, no log row | The comment did not reach the automation | `troubleshooting.md`, "Nothing fires" |

## Short version for later batches

Tests 1, 4 and the log check, on one keyword per batch.

## Daily check during the 7 day monitoring period

- Count comments containing each keyword and compare with log rows for the same day. A comment with no row is a miss.
- List rows with `failed` or `skipped` and read their reasons.
- Confirm nothing is live in both tools.
- Report to the owner in the format in `SKILL.md`.
