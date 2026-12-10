# Inventory JSON

One file describes the whole ManyChat setup in a tool-neutral shape. The scripts read it, the owner can review it, and it is the record of the wording once ManyChat is gone. A complete fictional example is in `examples/inventory.example.json`.

The file holds the owner's message text and links. Keep it private and out of any public repository.

## Top level

| Field | Type | Notes |
|---|---|---|
| `schema_version` | string | `"1.0"` |
| `source` | object | `tool` (`"manychat"`), `captured_via` (`browser`, `api`, `manual` or a mix such as `api+browser`), `captured_at` (ISO time), `account` (`name`, `username`, `timezone`, `is_pro`), `notes` (list of strings) |
| `tags` | list | `{ "id", "name" }` |
| `custom_fields` | list | `{ "id", "name", "type", "description" }` |
| `bot_fields` | list | `{ "id", "name", "type", "description" }`, and `value` only if the owner wants it stored |
| `growth_tools` | list | `{ "id", "name", "type" }` as the API returns them |
| `flows` | list | One entry per automation, described below |

## A flow

| Field | Type | Notes |
|---|---|---|
| `id` | string | ManyChat's flow id (the `ns` value), or any stable id |
| `name` | string | As shown in ManyChat |
| `status` | string | `live`, `stopped`, `draft` or `unknown`. Update it as flows are stopped during switch-over |
| `channel` | string | `instagram`, `facebook`, `tiktok` or `unknown` |
| `content_captured` | boolean | `false` for flows that came from the API with a name only |
| `trigger` | object or null | Described below |
| `steps` | list | In the order a person experiences them |
| `notes` | string | Optional. Anything that did not fit |

### trigger

| Field | Notes |
|---|---|
| `type` | `comment`, `dm_keyword`, `story_reply`, `story_mention`, `live_comment`, `new_follower`, `ref_link` or `other` |
| `keywords` | Exactly as entered in ManyChat, every case variant as its own entry |
| `match` | `word` (ManyChat "contains specific words"), `contains`, or `exact` (ManyChat "equals" / "is") |
| `exclude_keywords` | List, usually empty |
| `post` | Comment triggers only. `{ "scope": "all" }` or `{ "scope": "single", "permalink": "...", "media_id": "..." }`. `media_id` is the numeric Instagram media id, not the code in the URL |
| `public_replies` | The public reply lines, in ManyChat's order |

### steps

Each step has a `type`.

| `type` | Fields | Meaning |
|---|---|---|
| `message` | `text`, optional `confirm` `{ "kind": "button" or "quick_reply", "title" }`, optional `buttons` `[ { "title", "url" } ]` | One DM. `confirm` is a control that continues the flow when tapped. `buttons` are link buttons |
| `tag` | `tag`, `when` (`on_confirm_tap`, `on_link_click` or `in_sequence`) | A tag being added, and what causes it |
| `question` | `text`, `save_to` | ManyChat asks for input (for example an email) and waits |
| `delay` | `minutes` | A wait. Everything after it is treated as a follow-up |
| `condition` | `if` (`tag_absent` or `tag_present`), `tag` | A check that decides whether the next message is sent |

Copy `text`, `title` and `url` character for character, including emoji, line breaks and every tracking parameter.

## Worked example

From `examples/inventory.example.json` (fictional): a comment keyword on every post with a confirm button, a tracked link, a tag on click and a 30 minute follow-up that only goes to people who did not click.

```json
{
  "id": "content-example-0001",
  "name": "GUIDE comment to DM",
  "status": "live",
  "channel": "instagram",
  "content_captured": true,
  "trigger": {
    "type": "comment",
    "keywords": ["GUIDE", "guide", "Guide"],
    "match": "word",
    "exclude_keywords": [],
    "post": { "scope": "all" },
    "public_replies": ["Sent! Check your DMs", "On its way to your DMs", "Just messaged you"]
  },
  "steps": [
    { "type": "message",
      "text": "Hi! Want the free planning guide?\n\nTap below and I will send it.",
      "confirm": { "kind": "button", "title": "Send it" } },
    { "type": "message",
      "text": "Here it is. Everything is on one page:",
      "buttons": [ { "title": "Get the guide",
                     "url": "https://example.com/guide?utm_source=instagram&utm_medium=dm&utm_campaign=guide" } ] },
    { "type": "tag", "tag": "guide-clicked", "when": "on_link_click" },
    { "type": "delay", "minutes": 30 },
    { "type": "condition", "if": "tag_absent", "tag": "guide-clicked" },
    { "type": "message", "text": "Still want the guide? The link is in the message above." }
  ]
}
```

How the diff script reads it for a comment flow: the first message with a `confirm` is the opening DM, the next message is the DM that delivers the link, the first `tag` is compared with Zernio's `clickTag`, and each `delay` starts a follow-up that a comment automation cannot hold.

## What the scripts check

`scripts/diff_inventory_zernio.py` compares each captured flow with the Zernio automation or workflow that has the same keywords (and the same post, for comment flows). `scripts/keyword_collisions.py` reads `status`, `channel`, `trigger` and message buttons. Neither script changes anything in ManyChat or Zernio.
