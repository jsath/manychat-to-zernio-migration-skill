# Feature map: ManyChat to Zernio

Labels (**Run**, **Docs**, **Test first**, **No equivalent**) are defined in `SKILL.md`. "Run" here means the Zernio object was created inactive, read back, compared with ManyChat field by field and then activated on 10 Dec 2026 through the v1 MCP server, after its ManyChat counterpart was stopped. When this was written the activated automations had recorded no comment or DM yet, so anything about behaviour on a live comment is still **Docs** or **Test first** wherever it says so.

Zernio tool names are v1 MCP tools. The v2 operation for each is in `zernio-calls.md`.

Sources: Zernio "ManyChat-style automations" https://docs.zernio.com/guides/manychat-patterns, "Create comment automation" https://docs.zernio.com/comment-automations/create-comment-automation, "Workflows" https://docs.zernio.com/products/automations/workflows, "Create workflow" https://docs.zernio.com/workflows/create-workflow, Instagram inbox https://docs.zernio.com/platforms/instagram/inbox, TikTok inbox https://docs.zernio.com/platforms/tiktok/inbox.

## Contents

1. Triggers
2. Messages and buttons
3. Tags, fields and contacts
4. Follow-ups and logic
5. Known gaps and their workarounds
6. Limits Zernio documents

## 1. Triggers

| ManyChat feature | Zernio equivalent | Tool or endpoint | Status |
|---|---|---|---|
| Post or Reel comment keyword, all posts | Comment automation, `trigger: comment`, `keywords`, no `platformPostId` | `comment_automations_create_comment_automation` / `POST /v1/comment-automations` | **Run** |
| Post or Reel comment keyword, one post | Same, with `platformPostId` set to the numeric media id | same | **Run** |
| "Contains specific words" | `matchMode: "word"` (standalone word). The default `contains` also matches inside other words | same | **Run** (stored), matching behaviour **Docs** |
| "Equals" / "is" | `matchMode: "exact"` (comment automation) or `matchType: "exact"` (workflow) | same / `workflows_create_workflow` | **Run** for workflows |
| Case variants entered separately | Keep every variant. Whether comment keyword matching ignores case is not stated in the docs we read | same | **Test first** (lowercase comment in `test-plan.md`) |
| Exclude words | `excludeKeywords` | same | **Docs** |
| Rotating public replies | `commentReply` plus up to 5 `commentReplyVariations`, picked at random | same | **Run** (stored) |
| Instagram DM keyword | Workflow with `triggerType: "inbound_message"`, `keywords`, `matchType` (`any`, `contains`, `exact`, `regex`) | `workflows_create_workflow`, `workflows_activate_workflow` / `POST /v1/workflows` | **Run** |
| Same keyword by comment and by DM | `alsoMatchInDms: true` on the comment automation | `comment_automations_create_comment_automation` | **Docs** |
| TikTok DM keyword | Workflow on the TikTok account, `inbound_message` | `workflows_create_workflow` | **Run** (created, activated). A live message not recorded |
| Story reply keyword | `trigger: "story_reply"` | `comment_automations_create_comment_automation` | **Docs** |
| Story mention | `trigger: "story_mention"`, no keywords | same | **Docs** |
| Live comment keyword | `trigger: "live_comment"` | same | **Docs** |
| Ref link (ig.me with `ref`) | Workflow with a `referral` trigger | `workflows_create_workflow` | **Docs** |
| New follower | None | | **No equivalent** (section 5) |

## 2. Messages and buttons

| ManyChat feature | Zernio equivalent | Status |
|---|---|---|
| Opening DM with a button that continues the flow ("Send it") | `audience.tapToUnlock: true` with `followGate.message` (the opening text) and `followGate.buttonLabel`. The real DM is sent on the tap, with no follow check | **Run** (stored). Delivery of that button to a non-follower: **Test first** (section 5) |
| Opening DM with a quick reply that continues the flow | Built the same way, so the chip becomes a button. Zernio's docs say quick reply chips do not render in Message Requests, where a DM to a new commenter lands | **Run** (built as a button). Tell the owner it looks different |
| DM with link buttons | `dmMessage` plus `buttons` of type `url` | **Run** (stored) |
| Two link buttons on one DM | Two entries in `buttons` (up to 3) | **Run** (stored) |
| Link shortener and click counts | `linkTracking` (on by default) sends link buttons through a tracked redirect | **Run** (stored on). Tracking parameters surviving the redirect: **Test first** |
| A link written inside the message text | Stays as plain text. `linkTracking` is documented for link buttons | **Run** (stored) |
| `{{first name}}` style personalisation | `{{first_name}}`, `{{name}}`, `{{username}}` in comment automations, `{{contact.name}}` in workflows. Rewrite the placeholder, keep the rest of the text | **Docs** |
| Image, video or file in the DM | `dmMedia`, sent as a second message | **Docs** |
| Typing indicator delays between messages | None documented. A workflow `delay` node waits whole minutes | **Docs** |
| Buttons in TikTok DMs | Not available. `send_message` buttons are Instagram and Facebook only. Keep the link in the text | **Docs** |

## 3. Tags, fields and contacts

| ManyChat feature | Zernio equivalent | Status |
|---|---|---|
| Add tag when the link is clicked | `clickTag` on the comment automation (needs `linkTracking`) | **Run** (stored). A tag appearing after a real click not recorded |
| Add tag when the confirm step is tapped | No field for it on a comment automation. `clickTag` moves the tag to the link click | **Run** (accepted as a difference). Workaround in section 5 |
| Add or remove tag as a step | Workflow `add_tag` / `remove_tag` nodes | **Docs** |
| Tag list | Tags exist on contacts as they are applied. Nothing to create up front | **Docs** |
| Custom user fields | `POST /v1/custom-fields`, workflow `set_field` node | **Docs** |
| Bot fields (account-wide values) | No counterpart found in the Zernio docs we read. Keep the values in the inventory | Not found |
| Contact list | Zernio creates a contact when a person interacts. Bulk import needs each person's platform identifier | **Docs**, the identifier question is **Test first** (`manychat-sources.md`) |
| Conversation history | On connect, Zernio replays up to 500 conversations and the newest 500 messages of each from Meta | **Docs** |
| Per-flow stats | Automation logs with status, gate button status and link click count | **Docs** |

## 4. Follow-ups and logic

| ManyChat feature | Zernio equivalent | Status |
|---|---|---|
| Smart Delay, then a nudge message | Not inside a comment automation. In a workflow: `delay` node, `{ "delayMinutes": n }`, maximum 43200 | Comment automation: **Run** (not built). Workflow: **Docs** |
| Condition "does not have tag" before the nudge | Workflow `condition` node with operator `not_has_tag` on `contact.tags` | **Docs** |
| Question step that waits for an answer | Workflow `wait_for_reply` with `saveAs`, then `set_field` | **Docs** |
| Send once per person | `repeatPolicy: { "mode": "once" }`, the default | **Run** (stored default) |
| Follow to unlock | `audience.followerStatus`, `whenUnknown: "verify"`, `followGate.*` | **Docs** |
| Like or hide the comment | `actions.likeComment`, `actions.hideComment`. Liking on Instagram needs a Facebook Login connection | **Docs** |
| Sequences over days | Sequences exist, but on Instagram every automated message still has to fall within 24 hours of the person's last message | **Docs** |

## 5. Known gaps and their workarounds

### No new-follower trigger (No equivalent)

Zernio's workflow triggers are `inbound_message`, `referral`, `story_mention`, `comment`, `reaction`, `whatsapp_event`, `api_call` and `lead_received`. Comment automation triggers are `comment`, `live_comment`, `story_reply` and `story_mention`. None fires on a new follow.

Options to put to the owner:

- Let the welcome flow end when ManyChat is disconnected.
- Keep only that flow in ManyChat. ManyChat then stays connected to the account, so thread ownership has to be checked (`troubleshooting.md`).
- Replace it with something that starts when the person writes: Instagram ice breakers (`/v1/accounts/{accountId}/instagram-ice-breakers`) or an `inbound_message` workflow with `onlyFirstMessage: true`. This is a different behaviour, not a copy (**Docs**).
- Ask Zernio for the feature. Include the exact flow so they can see the shape: trigger, delay, opening text, button.

### No follow-up step in comment automations (Run)

A comment automation sends the public reply, the optional confirm message and one DM. The "did you see it?" nudge that ManyChat sends after a Smart Delay has nowhere to go.

Workaround (**Docs**, not built in the run): rebuild the whole flow as a workflow with a `comment` trigger, then `send_message`, `delay`, a `condition` with `not_has_tag`, and the nudge. Costs to weigh: the workflow shape has its own rules for the opening message (next gap), and the nudge only arrives if the person messaged or tapped within the last 24 hours. Do this after the core flows are proven, as its own approved change.

### Quick reply versus button (Run)

A ManyChat quick reply used as the confirm step becomes a button under `tapToUnlock`. Zernio does accept `quickReplies` on the DM, but its docs say chips do not render in Message Requests. The wording stays the same. The control looks different. Get the owner's OK.

### Confirm button to a non-follower (Test first)

Zernio's docs point two ways:

- The `tapToUnlock` field description says the confirm message and its button go to every commenter.
- "ManyChat-style automations" says Instagram refuses buttons, cards and attachments in a private reply to a non-follower, which spends the comment's single private reply. The Workflows page says Instagram delivers only plain text to commenters who do not follow the account.

Settle it with the non-follower test in `test-plan.md` on a low-traffic keyword. If the button is refused, the documented fallback is a comment-triggered workflow that opens with plain text and waits for a reply:

- Opening message: the original opening text, with the button replaced by a typed instruction such as "reply YES and I will send it". That sentence is new wording, so the owner writes or approves it.
- `wait_for_reply`, then the DM with its link buttons, unchanged.
- Costs: people type instead of tap, and the public reply moves to a `reply_to_comment` node.

### Tag on the confirm tap

Either accept tag-on-click through `clickTag`, or make the confirm button a postback into a workflow (`payload: "zernio:workflow:<workflowId>"`) whose first node is `add_tag` (**Docs**). The second route replaces `tapToUnlock`, so it needs the non-follower test again.

### Question step and email capture

- A comment automation cannot ask a question between the tap and the link (**Run**: the step was left out and the owner was told).
- API v2 documents `contactGate` (`{ field: email | phone | either, message }`), which asks before the DM and sends the DM once a valid value comes back, and `contactDestinations`, which forwards the email to Kit, Klaviyo or Mailchimp with double opt-in (**Docs**, v2 only, not run).
- For any other email tool: a workflow `webhook` node or the `message.received` webhook into the owner's own endpoint (**Docs**).
- `contactGate` asks before the link, where ManyChat may have asked after the tap. Describe the change to the owner.

### Contacts and tags history

See `manychat-sources.md`. Plan on history staying in ManyChat unless a one-contact test import works.

## 6. Limits Zernio documents

`scripts/keyword_collisions.py` checks the inventory against the first four.

| Limit | Value |
|---|---|
| Button label | 20 characters |
| Buttons per message | 1 to 3 |
| DM text when buttons are attached | 640 characters (about 1000 without) |
| Extra public replies | 5 `commentReplyVariations` |
| Quick replies | 13, not combined with buttons |
| Private reply to a comment | One per comment, within 7 days of the comment (Meta rule) |
| Automated DM window | 24 hours after the person's last message (Meta rule) |
| Workflow delay | 43200 minutes |
| TikTok DMs | Reply only, Business account registered outside the EEA, Switzerland and the UK, up to 10 messages within 48 hours of the person's last message |

A ManyChat label longer than 20 characters cannot be copied as it is. Ask the owner for the shorter label. Do not trim it yourself.
