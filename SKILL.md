---
name: manychat-to-zernio
description: Migrate Instagram (and TikTok) DM automations from ManyChat to Zernio without double replies or lost wording. Reads the ManyChat setup through a logged-in browser session and/or the ManyChat API, maps each feature to its Zernio equivalent, builds everything inactive in Zernio, verifies it field by field, then switches over one keyword at a time with the account owner approving each step. Use this whenever someone wants to move, switch, migrate, copy or rebuild ManyChat flows, comment-to-DM keywords, keyword automations, tags or contacts in Zernio, asks "can Zernio replace ManyChat", wants to cancel or downgrade ManyChat without breaking live keywords, or hits a not_thread_owner error after connecting both tools.
---

# ManyChat to Zernio migration

Move comment-to-DM and DM-keyword automations from ManyChat to Zernio. The work is mostly careful copying under one hard constraint: Instagram allows one private reply per comment, so a keyword must never be live in both tools at once.

## Evidence labels

Every claim in this skill carries one of these labels. Keep using them when you report to the owner.

| Label | Meaning |
|---|---|
| **Run** | Done in a real migration on 10 Dec 2026, on Zernio API v1 through the v1 MCP server |
| **Docs** | Stated in the linked ManyChat or Zernio doc (read 10 Dec 2026). Not exercised in that run |
| **Test first** | Unproven, or the docs disagree with each other. Run the named test before relying on it |
| **No equivalent** | Zernio documents no way to do it |

Zernio API v1 is deprecated and its support ends on 7 Mar 2027. The run used v1. `references/zernio-calls.md` gives the v2 operation for every call and says which version each one was verified on.

## What changes

| ManyChat | Zernio |
|---|---|
| Flow with a "Post or Reel Comments" trigger | Comment automation (`trigger: comment`) |
| "Contains specific words" | `matchMode: "word"` |
| Rotating public replies | `commentReply` plus `commentReplyVariations` |
| Opening DM with a "send it" button | `audience.tapToUnlock` with `followGate.message` and `followGate.buttonLabel` |
| DM with link buttons | `dmMessage` plus `buttons` |
| Tag on link click | `clickTag` |
| DM keyword flow | Workflow with an `inbound_message` trigger |
| Smart Delay, conditions, questions | Workflow nodes (`delay`, `condition`, `wait_for_reply`). Not available inside a comment automation |
| New-follower trigger | No equivalent |

The full map, with the status of each row and the workarounds, is in `references/feature-map.md`.

## What you need

- ManyChat: a logged-in browser session the owner opens for you (path A), or an API token (path B), or both.
- Zernio: the MCP server or an API key, with the Instagram account already connected and healthy.
- The account owner, reachable for the approval gates below.
- A second Instagram account that does not follow the brand account, for the non-follower test.
- Python 3.8+ for the helper scripts (standard library only).

## The two source paths

| | Path A: browser | Path B: ManyChat API |
|---|---|---|
| How | An agent reads the logged-in ManyChat web app, read-only | `scripts/manychat_export.py` with a token in `MANYCHAT_API_TOKEN` |
| Flow content (message text, buttons, triggers, keywords, public replies, delays, conditions) | Yes (**Run**) | No. The API returns flow name, id and folder only (**Docs**) |
| Tags, custom fields, bot fields, growth tool names | Yes (**Run** for tags and fields) | Yes (**Docs**, script tested against fixtures, not a live token) |
| Contacts | Count and bulk actions visible. No CSV export was listed in the run | One subscriber at a time by id, or search. No list endpoint (**Docs**) |
| Needs | The owner logged in | A token from ManyChat Settings > API. ManyChat's help describes the API key as a Pro feature (confirm in the account) |

Use A when flow content has to be copied, which is almost always. Use B for a fast, exact list of tags, fields and flow names, and to read known subscribers. Combined: run B, then fill in each flow's trigger and steps from A. If neither is available, the owner fills in `examples/inventory.example.json` by hand. Details and doc URLs: `references/manychat-sources.md`.

## Hard rules

These came from real constraints. Explain them to the owner instead of working around them.

1. **One private reply per comment.** Both tools receive the same comment. Whichever answers second fails, or the person gets two public replies. For each keyword: stop it in ManyChat, confirm it shows as stopped, then activate it in Zernio. Never the other order.
2. **Build everything inactive.** In v1 a comment automation is active unless you send `is_active: false`. In v2 a comment automation is on unless you send `"status": "paused"`. Read back after every create and confirm it is off.
3. **Copy, never rewrite.** Keywords, message text, button labels, links, tracking parameters and tag names go across character for character, including emoji, line breaks and typos. If something cannot be copied (a label over 20 characters, a step with no equivalent), stop and ask. New wording is the owner's decision.
4. **No test messages on the owner's behalf without asking.** Posting a test comment or sending a DM from any account is an external action. Ask first, every time.
5. **Never print tokens.** Tokens stay in environment variables. Do not echo them, paste them into chat, write them into the inventory, or include them in a report.
6. **Pause in ManyChat, do not delete.** Stopped flows are the rollback path and the reference for wording. Deleting is the owner's call after the monitoring period.
7. **Thread ownership.** While another app owns an Instagram conversation, Zernio's sends answer `409 not_thread_owner` and its automations stay silent (**Docs**). On an Instagram Login connection Zernio cannot take the thread back. Fix it in Meta's conversation routing or by disconnecting the other tool's DM automation. See `references/switch-over-checklist.md`.
8. **24 hour window.** Automated messages only go out within 24 hours of the person's last message (**Docs**). Any follow-up you rebuild must fit inside it.
9. **Export before the ManyChat plan ends.** After cancellation the flow wording, tags and contact list may be out of reach. Finish the inventory, save the raw captures and decide what to do about contacts while the account still works.
10. **Do not activate with rewind during a migration.** v2 activation can answer comments from the previous hours. ManyChat may already have answered them.

## Approval gates

Stop and get an explicit yes from the owner before each of these. State what will happen and how to undo it.

| Gate | What you are asking |
|---|---|
| G1 | Read their ManyChat account (path A or B) and store the captures locally |
| G2 | Create the inactive automations in Zernio, after they have seen the capability map and the list of what will not carry over |
| G3 | Accept each DIFFERENCE and NOT BUILT line from the diff report |
| G4 | Stop the pilot keyword in ManyChat and activate it in Zernio |
| G5 | Post test comments or DMs, and from which accounts |
| G6 | Each further batch of keywords |
| G7 | Disconnect ManyChat from Instagram, and change Meta settings |
| G8 | Cancel or downgrade ManyChat. Money and possibly irreversible, always the owner's own action |

## Phases

### 1. Inventory

Capture every automation into one JSON file in the neutral format (`references/inventory-schema.md`, worked example in `examples/inventory.example.json`). Include stopped and draft flows and mark their status. Record the renewal or end date of the ManyChat plan, because it sets the deadline.

```bash
# Path B, optional. The token never appears on screen.
export MANYCHAT_API_TOKEN=...   # the owner sets this in their own shell
python3 scripts/manychat_export.py --out inventory.json
```

Then, for path A, read each automation and fill in `trigger` and `steps`. Keep the folder private (`chmod 700`): it holds the owner's message text.

### 2. Capability map

Go through `references/feature-map.md` row by row against the inventory. Give the owner a short table: each flow, how it will be built, and what will not carry over, with the workaround. Known gaps: no new-follower trigger, no follow-up step inside comment automations, quick replies become a button, no question step inside comment automations, email destinations limited to three tools. Run the collision and limit check:

```bash
python3 scripts/keyword_collisions.py inventory.json
```

### 3. Build inactive in Zernio

Check that the Instagram account in Zernio is the same account ManyChat runs on and that its connection is healthy. Create one comment automation per comment keyword flow and one workflow per DM keyword flow, all off. Field mapping, exact tool names and payload examples for v1 and v2: `references/zernio-calls.md`.

### 4. Verify field by field

Save the Zernio read-backs to files and compare:

```bash
python3 scripts/diff_inventory_zernio.py inventory.json zernio-comment-automations.json zernio-workflows.json
```

Fix every MISMATCH in Zernio. Take every NOT BUILT and DIFFERENCE line to the owner (gate G3). Re-read ManyChat just before switching over, in case a flow was edited since the inventory.

### 5. Switch over one keyword at a time

Pilot with the keyword that has the least traffic. Order for each keyword: stop in ManyChat, confirm stopped, activate in Zernio, read back. The owner's click-level steps, including the Meta settings: `references/switch-over-checklist.md`.

```bash
# After each activation: nothing may be live in both tools.
python3 scripts/keyword_collisions.py inventory.json --zernio zernio-comment-automations.json zernio-workflows.json
```

The inventory status is a snapshot, so update it (or re-capture) as flows are stopped.

### 6. Test

Run `references/test-plan.md` on the pilot keyword before moving the rest: non-follower comment, follower comment, lowercase keyword, tracking parameters, DM keyword, logs. The non-follower test decides whether the confirm button can stay or the plain-text fallback is needed.

### 7. Monitor

For 7 days, compare keyword comments against Zernio's log rows each day and look for `failed`, `skipped` and `409`. `references/troubleshooting.md` lists causes and fixes. Keep ManyChat flows stopped, not deleted.

### 8. Decommission

Only after the monitoring period is clean and the owner agrees: confirm nothing else calls ManyChat (webhooks, integrations, links in old posts), save the final captures, disconnect ManyChat from Instagram, then the owner cancels or downgrades. If a flow with no Zernio equivalent stays in ManyChat, ManyChat stays connected, so re-check thread ownership (rule 7).

## Reporting

At each gate, report in this shape:

```
Done: <what was read or built, with counts>
Matches: <n> fields identical
Needs your decision: <each DIFFERENCE or NOT BUILT, one line, with the workaround>
Unverified: <anything still labelled Test first>
Next step if you say yes: <one action, and how to undo it>
```

## Reference files

| File | Read it when |
|---|---|
| `references/manychat-sources.md` | Starting the inventory. What each path can read, with doc URLs |
| `references/inventory-schema.md` | Writing or checking the inventory JSON |
| `references/feature-map.md` | Building the capability map, or the owner asks "does Zernio do X" |
| `references/zernio-calls.md` | Creating, reading or activating anything in Zernio |
| `references/switch-over-checklist.md` | Handing the owner their steps |
| `references/test-plan.md` | Testing the pilot and each batch |
| `references/troubleshooting.md` | Anything fails or stays silent |
| `references/pricing-notes.md` | The owner asks what Zernio will cost |
