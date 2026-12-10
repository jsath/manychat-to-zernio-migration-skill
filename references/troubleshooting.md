# Troubleshooting

Two sections: what we ran into on 10 Dec 2026, and what Zernio's docs say can go wrong that we have not seen ourselves. No runtime send error had occurred when this was written: the automations had just been activated and had not yet handled a comment. So the second section is **Docs**, not experience. Add to the first section as you learn.

## Seen in the run

| What happened | Cause | What fixed it |
|---|---|---|
| A flow used a quick reply as its confirm step | Zernio's `tapToUnlock` sends a button, and its docs say quick reply chips do not render in Message Requests | Built it as a button with the same label. Reported to the owner as a difference |
| A tag was applied on the confirm tap in ManyChat | A comment automation only has `clickTag`, which applies on link click | Used `clickTag`, reported the timing change. Alternative in `feature-map.md` section 5 |
| A question step (asking for an email) sat between the tap and the link | A comment automation cannot ask a question there | Left the step out, the link follows the tap directly, owner told. Alternatives in `feature-map.md` section 5 |
| "Did you see it?" messages after a delay could not be built | Comment automations have no follow-up step | Not built. Listed for the owner as a later, separate change |
| We could not find how to configure a workflow delay | The Workflows guide lists node types. The per-node `config` shapes are on the "Create workflow" reference page | Read https://docs.zernio.com/workflows/create-workflow: `delay` is `{ delayMinutes }`, `condition` supports `not_has_tag` |
| No Zernio trigger for a new-follower welcome | Not offered | Left that flow running in ManyChat and wrote up the exact flow as a feature request |
| The build log said one fewer comment automation than Zernio held | Hand counting | Count from the read-back, not from memory. `diff_inventory_zernio.py` prints the counts it compared |
| `GET https://api.manychat.com/fb/page/getInfo` answered `401 {"status":"error","message":"Token is required"}` | No token sent | Set `MANYCHAT_API_TOKEN`. The script reports the message without printing the token |
| ManyChat help pages could not be read by an automated fetch (HTTP 403) | The help site blocks non-browser clients | Read them in a browser. This is why two ManyChat statements in `manychat-sources.md` are marked "confirm in the account" |
| A browser pane reading ManyChat covered the owner's screen | The browser tool opened in the foreground | Stopped at the owner's request, continued from saved captures, later reopened in the background |
| The ManyChat Contacts page listed no CSV export among its bulk actions | Not offered on that account | Told the owner contacts and tags would stay behind unless a test import works |

## Documented by Zernio, not yet seen by us

Source for most rows: https://docs.zernio.com/guides/manychat-patterns ("Handover with another app", "If it fails") and https://docs.zernio.com/platforms/instagram/inbox.

| Symptom | Cause per the docs | Fix per the docs |
|---|---|---|
| A send answers `409` with code `not_thread_owner`. Inbound messages arrive flagged `metadata.standby: true` and no automation answers them | Another app (ManyChat, the Instagram Inbox, a CRM) owns the conversation. `details.ownerAppId` names it when Meta reports it | Instagram Login connection: only the owner app can pass the thread back, so make Zernio the default app in the account's conversation routing settings or turn off the other tool's DM automation. Facebook Login connection: `take` through `POST /v1/inbox/conversations/{id}/thread-control`, which needs a default app set and take-control permission, otherwise Meta answers code `27` |
| Instagram refuses the private reply, and that comment gets no DM | Buttons, cards or attachments sent to a non-follower. The comment's single private reply is spent | Open with plain text and send buttons after the person replies (`feature-map.md` section 5). Test with a new comment: the old one cannot be answered again |
| Two public replies, or one tool's DM fails on every comment | The keyword is live in both tools | Stop it in ManyChat. Run `keyword_collisions.py` with fresh read-backs |
| Nothing fires and there is no log row | The automation is off, bound to a different post, or `platformPostId` holds the URL code and not the numeric media id | Read the automation back. Compare `platformPostId` with the inventory `media_id` |
| Nothing fires for comments posted before activation | An activated automation answers only comments posted from that moment | Expected. Do not use v2 `rewind` if ManyChat may have answered those comments |
| A keyword fires on unrelated comments | `matchMode` was left at the default `contains`, which matches inside other words | Set `matchMode: "word"` |
| Log row `skipped` | Repeat rule (`once`), `dedupeSameTextHours`, an audience rule, or the monthly run allowance. The reason is in the row's `error` | Read the reason. For the allowance see `pricing-notes.md` |
| Runs stop part way through the month, API calls answer `403 automation_runs_allowance_exceeded` | 2,000 runs reached with no payment method on file | The owner adds a card |
| Sends fail with `403 message_allowance_exceeded` | 10,000 outbound messages reached with no card on file | The owner adds a card |
| `400` naming `cooldownHours` | `cooldownHours` sent with `repeatPolicy` mode `once`, or on a TikTok workflow | Remove it |
| `400` on a DM field of a comment automation | The account is TikTok, Threads, LinkedIn or YouTube, where comment automations only post the public reply | Send `commentReply` only, or use a DM-keyword workflow |
| `400 Text must be 640 characters or less when buttons are attached` | DM text too long for a button message | Ask the owner how to split or shorten it. Do not cut it yourself |
| `409` when creating or re-binding a comment automation | Another active automation already owns that post | Find it in the list and decide which one stays |
| Creating in v2 answers `400` with `details.problems` | The graph holds something that kind of automation cannot hold | Read each problem and its JSON path. Compare with a graph read from an existing automation |
| A comment-triggered workflow never starts | An active comment automation matched the same comment, and the automation wins | Expected. Use one or the other per keyword |
| The follow-up message never arrives | More than 24 hours since the person's last message, or TikTok's 48 hour reply window has passed | Shorten the delay. Automations cannot use message tags to go past the window |
| Health check reports the token expiring or scopes missing | The Instagram connection needs re-authorising | The owner reconnects the account in Zernio |
| "Sent" in the log but the person says nothing arrived | "Sent" means Meta accepted the private reply. Instagram reports no delivery, and the message can sit in Message Requests | Ask the person to check Message Requests |

## When something is not on this page

1. Read the log row or error body in full. Zernio errors carry a code and usually a pointer to the field.
2. Search Zernio's docs (`docs_search` on the MCP server, or https://docs.zernio.com) for the error code.
3. If the keyword is misbehaving on live traffic, pause it in Zernio first and tell the owner. Restarting the ManyChat flow is their decision.
4. Never retry by sending messages to real people as an experiment.
