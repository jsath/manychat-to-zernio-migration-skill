# ManyChat to Zernio migration skill

A Claude skill that moves Instagram comment-to-DM keywords and DM-keyword automations (and TikTok DM keywords) from ManyChat to Zernio. It reads the ManyChat setup, maps each feature to Zernio, builds everything switched off, checks it field by field against the original, and then switches over one keyword at a time with the account owner approving each step.

## What it does

- Inventories ManyChat through a logged-in browser session (flow content) and/or the ManyChat API (tags, fields, flow names).
- Maps every feature to its Zernio equivalent and names what will not carry over.
- Builds comment automations and workflows in Zernio, inactive.
- Compares the build with the inventory and prints every difference.
- Guides the switch-over so a keyword is never live in both tools, with a test plan and a troubleshooting page.

## Requirements

- Claude with skills (Claude Code, or another client that loads skills).
- Zernio: the MCP server connected, or an API key. The Instagram account already connected in Zernio.
- ManyChat: a browser tool the agent can use on a session you have logged in to, or an API token (ManyChat Settings > API), or both.
- Python 3.8 or later for the scripts. No packages to install.
- A second Instagram account that does not follow yours, for testing.

## Install

Clone this repo into your skills folder as `manychat-to-zernio`:

```bash
git clone https://github.com/jsath/manychat-to-zernio-migration-skill.git ~/.claude/skills/manychat-to-zernio
```

Then ask Claude something like "migrate my ManyChat automations to Zernio".

## Running the scripts yourself

```bash
cd ~/.claude/skills/manychat-to-zernio

# 1. Optional: export tags, fields and flow names from the ManyChat API
export MANYCHAT_API_TOKEN=...          # never printed or stored by the script
python3 scripts/manychat_export.py --out inventory.json

# 2. Check the inventory for keyword collisions and Zernio limits
python3 scripts/keyword_collisions.py inventory.json

# 3. Compare the inventory with what was built in Zernio
python3 scripts/diff_inventory_zernio.py inventory.json zernio-comment-automations.json zernio-workflows.json

# 4. During switch-over: nothing may be live in both tools
python3 scripts/keyword_collisions.py inventory.json --zernio zernio-comment-automations.json zernio-workflows.json

# Tests (offline)
python3 scripts/tests/run_tests.py
```

Try steps 2 and 3 on the fictional files in `examples/` to see the output format.

## Limits, stated plainly

- **The ManyChat API does not return flow content.** No message text, buttons, triggers or keywords, and no list of all contacts. Flow content comes from the browser path or from copying by hand. See `references/manychat-sources.md`.
- **`manychat_export.py` is tested against recorded fixtures, not a live token.** We had no ManyChat API token. Its request building and parsing are tested offline against a local stub that replays responses shaped after ManyChat's published swagger. The only live call made was an unauthenticated one, which returned the documented 401.
- **Verified on Zernio API v1.** The migration this skill is based on ran on 10 Dec 2026 through Zernio's v1 MCP server. API v1 is deprecated and its support ends on 7 Mar 2027. The v2 operation for each call is listed from Zernio's route map but was not run by us.
- **Some behaviour is still untested**, and is labelled "Test first" wherever it appears: whether a confirm button reaches a non-follower, whether keyword matching ignores case, whether tracking parameters survive the tracked redirect, and whether ManyChat contact ids can be imported. The test plan covers each.
- **Some ManyChat features have no Zernio equivalent** at the time of writing, including a new-follower trigger and follow-up steps inside comment automations. `references/feature-map.md` lists each with a workaround.
- **Meta and ManyChat menu paths change.** Paths in the owner checklist are dated and marked where they may differ.
- The scripts read local files and the ManyChat API. They never write to ManyChat or Zernio.

## Privacy

The inventory and Zernio read-backs contain your message text, links and possibly contact data. Keep them out of public repositories. The export script writes files readable only by you. All examples shipped with this skill are fictional.

## Files

```
SKILL.md                              the workflow, hard rules and approval gates
references/manychat-sources.md        browser path, API path, what each can read
references/inventory-schema.md        the inventory JSON format
references/feature-map.md             ManyChat feature to Zernio equivalent, with status
references/zernio-calls.md            exact tools, endpoints and payloads, v1 and v2
references/switch-over-checklist.md   click-level steps for the account owner
references/test-plan.md               tests and logs to check
references/troubleshooting.md         errors and fixes
references/pricing-notes.md           what Zernio's pricing pages say, dated
scripts/manychat_export.py            ManyChat API to inventory JSON
scripts/diff_inventory_zernio.py      inventory versus Zernio build
scripts/keyword_collisions.py         collisions, live-in-both and limit checks
scripts/tests/                        offline tests and fixtures
examples/                             fictional inventory and Zernio read-back
```

## Credit and licence

Built by Johann Sathianathen, co-founder of [Cyndra AI](https://www.cyndra.ai). MIT licence, see `LICENSE`.

Not affiliated with ManyChat or Zernio. Check both products' current documentation before relying on any detail here.
