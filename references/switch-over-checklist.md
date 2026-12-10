# Switch-over checklist for the account owner

Hand this to the owner. Part A is theirs. Part B is what the agent does on their word. Fill the bracketed parts from the inventory before sending it.

Menu paths were written on 10 Dec 2026. In ManyChat, the Automations list, the Stop button, the Contacts page and Settings (tags, fields, billing) were seen in the run. Every path marked "may differ" (Zernio's dashboard, Instagram, Meta) was not clicked through by us, and Meta's menus move often. If a path does not match, search the settings for the words in quotes.

Why the order matters: Instagram lets a business send one private reply per comment. ManyChat and Zernio both see every comment. If both are live on a keyword, the second one to answer fails or posts a second public reply. So each keyword is stopped in ManyChat before it is switched on in Zernio.

## Part A. Owner steps

### A1. Find the date ManyChat stops (2 minutes)

- ManyChat > Settings > Billing. Note the plan and the date the current period ends.
- Tell the agent the date. The whole migration is planned backwards from it.
- If a post that asks people to comment a keyword is scheduled, that keyword has to be live in Zernio before the post goes out. List those posts and dates.

### A2. Confirm both tools are on the same Instagram account (1 minute)

- Zernio dashboard > Accounts (may differ): note the Instagram handle. The agent can also read it with `accounts_list`.
- ManyChat > Settings > Instagram (may differ): it must be the same handle.

### A3. Payment method in Zernio (1 minute)

- Zernio dashboard > Billing (may differ): check whether a card is on file. Zernio's docs say that without one, automations pause after 2,000 runs in a month (`pricing-notes.md`).

### A4. Approve the build

- Read the capability map and the diff report from the agent. Say yes or no to each line marked DIFFERENCE or NOT BUILT.

### A5. Pilot keyword: stop it in ManyChat

The agent names one low-traffic keyword: [PILOT KEYWORD].

- ManyChat > Automation: open that automation and press "Stop", or switch its trigger off in the Automations list. The page shows it as stopped. (As seen in the run.)
- Do not delete it. A stopped automation is the way back.
- Tell the agent "stopped". The agent confirms it sees the stopped state, switches on the Zernio twin and reads it back.

If the agent has your browser session and your approval (gate G4), it can press Stop for you. It was done that way in the run.

### A6. Test the pilot (10 minutes)

Follow `test-plan.md` tests 1 to 5. In short:

1. From an account that does not follow you, comment [PILOT KEYWORD] on any post it covers.
2. Expect a public reply, then a DM (look in Message Requests) with the text "[OPENING TEXT]" and the button "[CONFIRM LABEL]".
3. Tap the button. Expect "[LINK MESSAGE TEXT]" with the button "[LINK LABEL]".
4. Tap it. The page should open with the full address, tracking parameters included: [EXPECTED URL].
5. Repeat from an account that follows you, on a different post.
6. Send the agent a screenshot of each step.

### A7. Say "go" for the rest, or "go except ..."

The agent then moves the remaining keywords in batches, lowest traffic first, and reports after each batch. For each keyword the order is the same: stop in ManyChat, confirm stopped, activate in Zernio, read back.

### A8. After the monitoring period: disconnect ManyChat from Instagram

Do this only when every keyword has run cleanly in Zernio for 7 days, and only if no flow is staying in ManyChat.

a. ManyChat > Settings > Instagram > disconnect the channel (may differ).

b. Remove ManyChat's access to the Instagram account (may differ): Instagram app > Settings and activity > Website permissions > Apps and websites > Active > ManyChat > Remove. If ManyChat is also listed under Meta Business Suite > Settings > Business integrations, remove it there too.

c. Check that connected tools may read messages (may differ): Instagram app > Settings and activity > Messages and story replies > Message controls > Connected tools > "Allow access to messages" is on. Zernio needs it to send DMs.

d. Conversation routing (may differ): if Meta Business Suite shows "Conversation routing" or a "Default app" setting under Settings > Inbox or advanced messaging, set Zernio as the app that handles messages. Zernio's docs say that an account connected with Instagram Login cannot take a conversation back from another app, so the default app setting, or removing the other app, is what prevents `409 not_thread_owner`.

### A9. Cancel or downgrade ManyChat

Your decision and your click. Before you do:

- [ ] The inventory and raw captures are saved somewhere you control.
- [ ] You have decided what happens to the contact list and tags (`manychat-sources.md`, "Contacts").
- [ ] Nothing else uses ManyChat: integrations, webhooks from your site, short links in old messages. Old ManyChat short links may stop working after cancellation. Check ManyChat's own policy.
- [ ] Any flow with no Zernio equivalent (for example a new-follower welcome) has a decision: let it end, or keep ManyChat for it.

## Part B. Agent steps, on the owner's word

| Step | Action | Undo |
|---|---|---|
| B1 | Before each activation, re-read the ManyChat automation and confirm it is stopped | |
| B2 | Activate the Zernio twin (`zernio-calls.md` section 7) and read it back | Pause it: one call |
| B3 | Run `keyword_collisions.py` with fresh Zernio read-backs. Zero LIVE IN BOTH | |
| B4 | After the owner's tests, read the logs and report (`test-plan.md`) | |
| B5 | If the non-follower test fails, pause that keyword, tell the owner, and propose the plain-text fallback. Restart the ManyChat flow only if the owner asks | |
| B6 | Batches: keywords on every post with little traffic, then keywords bound to one post, then DM keywords, then the busiest keyword last | Per keyword |
| B7 | Daily for 7 days: the monitoring check in `test-plan.md` | |

## Rollback for one keyword

1. Pause the Zernio automation or workflow and confirm it reads back as off.
2. The owner starts the ManyChat automation again.
3. Run the collision check.

Comments posted while both were off get no automatic reply. Zernio's docs say an activated automation answers only comments posted from that moment.

## What was done this way in the run

On 10 Dec 2026, comment keywords and DM keywords were switched one at a time in this order: ManyChat automation stopped and seen as stopped, then the Zernio automation set active and read back as active. Afterwards the ManyChat list showed the migrated automations as stopped and nothing deleted. One flow with no Zernio equivalent was left running in ManyChat on purpose. Steps A6 (tests) and A8 (Meta settings) had not been done when this was written.
