# Zernio calls

Exact tool names, endpoints and payload shapes, with the version each was verified on. All ids, text and links below are fictional.

## Contents

1. Versions and how to reach them
2. Call table: v1 (verified) and v2 (documented)
3. Before building
4. Comment keyword flow: field mapping and v1 payload
5. DM keyword flow: workflow payload
6. Read back, save, compare
7. Activate and pause
8. Logs
9. v2 notes
10. Contacts and fields

## 1. Versions and how to reach them

| | API v1 | API v2 |
|---|---|---|
| REST base URL | `https://zernio.com/api/v1` | `https://api.zernio.com/v2` |
| MCP server | `https://mcp.zernio.com/mcp` | `https://mcp.zernio.com/v2/mcp` |
| How MCP tools are found | `search_tools`, then `call_tool` with the exact name | A few pinned tools, everything else through `search_operations` and `call_operation` |
| Status | Deprecated. Support ends 7 Mar 2027. Zernio's docs say it keeps working after that without updates | Current |
| In this skill | Every **Run** label | **Docs** only. We did not connect the v2 server |

Guides: "Migrate SDKs and MCP to v2" https://docs.zernio.com/resources/migrations/migrate-sdk-and-mcp-to-v2, automations route map https://docs.zernio.com/resources/migrations/v1-to-v2/automations, MCP tool map https://docs.zernio.com/resources/migrations/v1-to-v2/mcp-tools.

v1 and v2 share the same key, team and data (**Docs**), so automations built through v1 can be read and managed through v2.

If you are on the v2 server, find each operation with `search_operations` (for example "create automation") and run it with `call_operation`, passing `operation_id` and `arguments`. Confirm the schema it returns before sending. Do not assume a v1 tool name exists there.

## 2. Call table

v1 MCP tool arguments are snake_case (`is_active`). REST bodies are camelCase (`isActive`).

| Purpose | v1 MCP tool | v1 REST | Verified | v2 operation (route map) |
|---|---|---|---|---|
| Find the account | `accounts_list` | `GET /v1/accounts` | **Run** v1 | `listAccounts`, pinned tool `list_accounts` |
| Connection health and scopes | `accounts_get_account_health` | `GET /v1/accounts/{accountId}/health` | **Run** v1 | `getAccountHealth` |
| List comment automations | `comment_automations_list_comment_automations` | `GET /v1/comment-automations` | **Run** v1 | `listAutomations` with `kind=comment` |
| Create a comment automation | `comment_automations_create_comment_automation` | `POST /v1/comment-automations` | **Run** v1 | `createAutomation` (`POST /v2/automations`) |
| Change or activate one | `comment_automations_update_comment_automation` | `PATCH /v1/comment-automations/{automationId}` | **Run** v1 (`is_active: true`) | `updateAutomation`, `activateAutomation`, `pauseAutomation` |
| Read one in the unified shape | `automations_get_automation` | `GET /v1/automations/{automationId}` | **Run** v1 | `getAutomation` |
| Comment automation logs | `comment_automations_list_comment_automation_logs` | `GET /v1/comment-automations/{automationId}/logs` | **Docs** | `listAutomationRuns` |
| Create a workflow (draft) | `workflows_create_workflow` | `POST /v1/workflows` | **Run** v1 | `createAutomation` |
| List workflows | `workflows_list_workflows` | `GET /v1/workflows` | **Run** v1 | `listAutomations` with `kind=workflow` |
| Read a workflow with its graph | `workflows_get_workflow` | `GET /v1/workflows/{workflowId}` | **Run** v1 | `getAutomation` |
| Activate a workflow | `workflows_activate_workflow` | `POST /v1/workflows/{workflowId}/activate` | **Run** v1 | `activateAutomation` |
| Pause a workflow | `workflows_pause_workflow` | `POST /v1/workflows/{workflowId}/pause` | **Docs** | `pauseAutomation` |
| Workflow runs | `workflows_list_workflow_executions` | `GET /v1/workflows/{workflowId}/executions` | **Docs** | `listAutomationRuns` |
| Sample test body | `automations_get_automation_test_sample` | `GET /v1/automations/{automationId}/test/sample` | **Docs** | `getAutomationDryRunSample` |
| Who owns a conversation | (REST) | `POST /v1/inbox/conversations/{id}/thread-control` | **Docs** | see the v2 inbox route map |
| Search the docs | `docs_search` | | **Run** v1 | |

## 3. Before building

1. `accounts_list` filtered to Instagram. Note the `accountId` and the profile id. Ask the owner to confirm the handle is the same account ManyChat is connected to.
2. `accounts_get_account_health`. The status should be healthy and the granted scopes should include comment and message management. Note the token expiry date for the owner.
3. `comment_automations_list_comment_automations` and `workflows_list_workflows`. Record what already exists so the diff does not blame the migration for older automations, and so you never edit something you did not create.
4. Workflows need inbox access on the account (**Docs**: https://docs.zernio.com/products/automations/workflows).

## 4. Comment keyword flow

### Field mapping

| Inventory | Zernio field (REST name) |
|---|---|
| `trigger.keywords` | `keywords`, every entry, same case |
| `trigger.match` `word` / `contains` / `exact` | `matchMode` `word` / `contains` / `exact`. Always send it: the default is `contains` |
| `trigger.exclude_keywords` | `excludeKeywords` |
| `trigger.post.scope` `all` | omit `platformPostId` |
| `trigger.post.media_id` | `platformPostId` (numeric media id, not the URL code) |
| `trigger.public_replies[0]` | `commentReply` |
| `trigger.public_replies[1..]` | `commentReplyVariations` (up to 5) |
| First message with `confirm` | `audience.tapToUnlock: true`, `followGate.message` = its text, `followGate.buttonLabel` = the confirm title |
| The message that delivers the link | `dmMessage` = its text, `buttons` = `[ { "type": "url", "title", "url" } ]` |
| `tag` step | `clickTag` (applied on link click) |
| Not live yet | `isActive: false` |

Leave `linkTracking`, `repeatPolicy` and `publicReplyPolicy` at their defaults (on, `once`, `after_dm`) unless the owner asks otherwise. Steps after a `delay`, and `question` steps, have no field here (see `feature-map.md` section 5).

### v1 MCP call (Run)

Tool `comment_automations_create_comment_automation`, called through `call_tool`:

```json
{
  "profile_id": "aaaaaaaaaaaaaaaaaaaa0001",
  "account_id": "aaaaaaaaaaaaaaaaaaaa0002",
  "name": "GUIDE comment to DM (from ManyChat)",
  "trigger": "comment",
  "keywords": ["GUIDE", "guide", "Guide"],
  "match_mode": "word",
  "comment_reply": "Sent! Check your DMs",
  "comment_reply_variations": ["On its way to your DMs", "Just messaged you"],
  "audience": { "tapToUnlock": true },
  "follow_gate": {
    "message": "Hi! Want the free planning guide?\n\nTap below and I will send it.",
    "buttonLabel": "Send it"
  },
  "dm_message": "Here it is. Everything is on one page:",
  "buttons": [
    { "type": "url", "title": "Get the guide",
      "url": "https://example.com/guide?utm_source=instagram&utm_medium=dm&utm_campaign=guide" }
  ],
  "click_tag": "guide-clicked",
  "is_active": false
}
```

For a flow bound to one post add `"platform_post_id": "17900000000000001"`.

The same call over REST is `POST https://zernio.com/api/v1/comment-automations` with header `Authorization: Bearer $ZERNIO_API_KEY` and the camelCase names (`profileId`, `accountId`, `matchMode`, `commentReply`, `commentReplyVariations`, `followGate`, `dmMessage`, `clickTag`, `platformPostId`, `isActive`). The docs give this form (**Docs**). The run used the MCP tool.

Read-back shape from `comment_automations_list_comment_automations` (**Run**): `{ "success": true, "automations": [ { "id", "name", "platform", "trigger", "accountId", "platformPostId", "keywords", "matchMode", "commentReply", "commentReplyVariations", "repeatPolicy", "linkTracking", "clickTag", "dmMessage", "buttons", "publicReplyPolicy", "audience", "followGate", "alsoMatchInDms", "isActive", "stats", ... } ] }`.

## 5. DM keyword flow

Tool `workflows_create_workflow` (**Run**, Instagram and TikTok). A workflow is created as a draft and stays off until activated.

```json
{
  "profile_id": "aaaaaaaaaaaaaaaaaaaa0001",
  "account_id": "aaaaaaaaaaaaaaaaaaaa0002",
  "platform": "instagram",
  "name": "DM keyword PRICING (from ManyChat)",
  "entry_node_id": "n_trigger",
  "nodes": [
    { "id": "n_trigger", "type": "trigger",
      "config": { "triggerType": "inbound_message", "keywords": ["pricing", "Pricing"], "matchType": "exact" } },
    { "id": "n_msg", "type": "send_message",
      "config": { "messageType": "text", "text": "Here is how pricing works:",
                  "buttons": [ { "type": "url", "title": "See pricing",
                                 "url": "https://example.com/pricing?utm_source=instagram&utm_medium=dm&utm_campaign=pricing" } ] } },
    { "id": "n_end", "type": "end", "config": {} }
  ],
  "edges": [
    { "id": "e1", "source": "n_trigger", "target": "n_msg" },
    { "id": "e2", "source": "n_msg", "target": "n_end" }
  ]
}
```

- `platform` defaults to `whatsapp`. Always send it.
- TikTok: set `"platform": "tiktok"` and the TikTok account id, and send text only. Buttons and quick replies on `send_message` are Instagram and Facebook only, and `cooldownHours` is refused on TikTok (**Docs**).
- ManyChat "contains" maps to `matchType: "contains"`, "equals" to `"exact"`. Workflow triggers have no whole-word mode.
- A follow-up after a delay is a `delay` node (`{ "delayMinutes": 5 }`) before a second `send_message`, optionally behind a `condition` node (`rules: [ { "id", "variable": "contact.tags", "operator": "not_has_tag", "value": "<tag>" } ]`, edges keyed by the rule id or `default`). Node shapes are from "Create workflow" (**Docs**). The run did not build these.

## 6. Read back, save, compare

After building, read everything back and save the answers as files for the diff script:

- `comment_automations_list_comment_automations` to `zernio-comment-automations.json`
- `workflows_get_workflow` for each workflow, collected as `{ "workflows": [ ... ] }` in `zernio-workflows.json`. The list call returns names and status without the graph, so the diff needs the per-workflow read.

The script accepts the raw answers, including an MCP answer wrapped as `{ "result": "<json text>" }`.

```bash
python3 scripts/diff_inventory_zernio.py inventory.json zernio-comment-automations.json zernio-workflows.json
```

These files hold the owner's wording. Keep them with the inventory, private.

## 7. Activate and pause

Only after the ManyChat flow for that keyword shows as stopped (hard rule 1).

| Object | Activate (**Run** v1) | Pause |
|---|---|---|
| Comment automation | `comment_automations_update_comment_automation` with `{ "automation_id": "...", "is_active": true }` | same tool, `"is_active": false` (**Docs**) |
| Workflow | `workflows_activate_workflow` with `{ "workflow_id": "..." }` | `workflows_pause_workflow` (**Docs**) |

Read back after each call and confirm the state. Documented behaviour worth knowing:

- An activated comment automation answers only comments posted from that moment. Comments left while it was off get no DM.
- When a comment automation and a comment-triggered workflow both match a comment, the automation answers and the workflow does not start.
- Pausing a workflow stops new runs. Runs already in progress finish.

## 8. Logs

`comment_automations_list_comment_automation_logs` shows each attempt with `status` (`pending`, `sent`, `failed`, `skipped`, `gated`), `publicReplyPostedAt`, `gateButtonStatus` and link `clickCount` (**Docs**). Workflow runs: `workflows_list_workflow_executions`. A "sent" private reply means Meta accepted it. Instagram reports no delivery event, and the message can sit unopened in Message Requests.

## 9. v2 notes (Docs, not run)

- One endpoint holds every kind: `POST /v2/automations`. `trigger.type` picks the kind. `comment.keyword` is comment to DM. A flow trigger such as `inbound_message` with a `graph` is a workflow.
- **A v2 comment automation is on unless you send `"status": "paused"`.** A flow is a draft unless you send `"status": "active"`.
- Creating requires an `Idempotency-Key` header. Changing (`PATCH /v2/automations/{automationId}`) takes the `version` you read as `If-Match`.
- Ids are `id`, lists page with `cursor`, errors are typed.
- `POST /v2/automations/{automationId}/activate` accepts `{ "rewind": { "enabled": true, "windowHours": 24 } }`, which answers matching comments from before activation. Leave it out during a migration unless the owner is certain ManyChat did not answer in that window.
- Zernio's docs suggest writing a comment-to-DM graph by reading an existing one. This is the shape one automation came back in from `automations_get_automation` on v1 (**Run**, values replaced with fictional ones). We have not created an automation by sending this shape, so treat creation with it as **Test first**:

```json
{
  "kind": "comment",
  "name": "GUIDE comment to DM",
  "status": "paused",
  "platform": "instagram",
  "trigger": {
    "type": "comment.keyword",
    "profileId": "aaaaaaaaaaaaaaaaaaaa0001",
    "accountId": "aaaaaaaaaaaaaaaaaaaa0002",
    "targetType": "post",
    "filter": { "left": { "var": "comment.text" }, "op": "matches_text",
                "right": { "keywords": ["GUIDE", "guide", "Guide"], "mode": "word" } },
    "entry": ["gate"]
  },
  "graph": {
    "nodes": [
      { "id": "reply", "type": "comments.reply",
        "config": { "text": "Sent! Check your DMs",
                    "variations": ["On its way to your DMs", "Just messaged you"],
                    "publicReplyPolicy": "after_dm", "secondsAfterTrigger": 0 } },
      { "id": "gate", "type": "messages.send",
        "config": { "via": "trigger", "unlock": "tap",
                    "text": "Hi! Want the free planning guide?\n\nTap below and I will send it.",
                    "confirmLabel": "Send it" } },
      { "id": "gate_wait", "type": "wait_for_event", "config": { "event": "button_tap" } },
      { "id": "dm", "type": "messages.send",
        "config": { "via": "trigger", "text": "Here it is. Everything is on one page:",
                    "buttons": [ { "type": "url", "title": "Get the guide",
                                   "url": "https://example.com/guide?utm_source=instagram&utm_medium=dm&utm_campaign=guide" } ],
                    "linkTracking": true, "clickTag": "guide-clicked" } }
    ],
    "edges": [
      { "id": "gate:sent:gate_wait", "source": "gate", "target": "gate_wait", "sourceHandle": "sent" },
      { "id": "gate_wait:tapped:dm", "source": "gate_wait", "target": "dm", "sourceHandle": "tapped" },
      { "id": "dm:sent:reply", "source": "dm", "target": "reply", "sourceHandle": "sent" }
    ]
  },
  "limits": { "repeat": { "mode": "once" } }
}
```

`scripts/diff_inventory_zernio.py` reads this shape as well, so a v2 read-back can be compared the same way.

## 10. Contacts and fields (Docs)

- Bulk import: `contacts_bulk_create_contacts` / `POST /v1/contacts/bulk`, up to 1000 contacts per call. With an `accountId`, every row needs a `platformIdentifier`. Duplicates are skipped and new tags are merged. v2: `createContactImport` (`POST /v2/contacts/imports`), which runs as a job.
- Custom fields: `custom_fields_create_custom_field` / `POST /v1/custom-fields`. v2: `createContactField`.
- Export of the people comment automations sent a DM to: `GET /v2/automations/collected-contacts/export` (CSV, at most 10,000 rows).

Importing contacts writes personal data into the owner's Zernio workspace. It needs its own approval and a one-contact test.
