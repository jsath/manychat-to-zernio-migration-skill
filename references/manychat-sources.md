# Reading the ManyChat setup

Two ways to read a ManyChat account, and what each one can and cannot see. Labels are defined in `SKILL.md`.

## Path A: browser (logged-in session)

An agent with a browser tool reads the ManyChat web app in a session the owner has already logged in to. This is the only path that returns flow content.

### Rules

- Never ask for the password. If a login screen appears, stop and ask the owner to log in.
- Read only. Do not click Preview, Publish, Set Live, Stop, Send, Export, Import or Delete, and do not type into any field during the inventory.
- Work in a background tab or window when the browser tool allows it. In the run, a pane that covered the owner's screen had to be stopped part way.
- Save raw captures to a private folder (`chmod 700`). They hold the owner's message text. If a billing page is captured, remove card and payment details before saving.

### What was read this way (Run)

| Page in ManyChat | What to capture |
|---|---|
| Automation list | Every automation: name, live or stopped or draft, channel, trigger summary, run count |
| Each automation's builder page | Trigger: keywords, match rule ("contains specific words", "equals", "contains"), exclude words, all posts or one post, the post itself, public reply lines. Every step: message text, buttons and quick replies and where they lead, actions (add tag), delays, conditions, questions |
| Settings > Tags | Tag names |
| Settings > Fields | Custom user fields and bot fields |
| Settings > Billing | Plan and the date the current period ends |
| Contacts | Total count, and which bulk actions are offered |

Menu names are as seen on 10 Dec 2026 and may differ in your account.

Notes from the run:

- For a comment trigger bound to one post, ManyChat's trigger data held the post's numeric Instagram media id. Zernio accepted that id as `platformPostId` (**Run**: created and read back). Record it as `post.media_id`.
- ManyChat shows the confirm step as a button or quick reply on the opening message whose target is the next message. Record it as `confirm`, not as a link button.
- A flow is a graph. Follow the buttons and "next" links from the opening message to write the steps in the order a person experiences them.
- ManyChat's internal page data is undocumented and can change. Capture the fields above from whatever the page shows. Do not depend on internal request names.
- Read the live state again right before switch-over. In the run a second read about an hour later matched the first except for run counts.

## Path B: ManyChat API

Source: the ManyChat swagger at https://api.manychat.com/swagger (specs at `/swagger/compileJson?type=Page_API` and `?type=Profile_API`), read 10 Dec 2026. Everything in this section is **Docs** unless marked. We had no ManyChat API token, so `scripts/manychat_export.py` is tested against recorded-shape fixtures, not a live token. One unauthenticated call was made: `GET /fb/page/getInfo` answered `401 {"status":"error","message":"Token is required"}`.

### Auth

- Header `Authorization: Bearer <token>`. The swagger's placeholder shows the token as an account id, a colon, then a secret.
- Where the token is created: ManyChat's help article "API Manychat" (https://help.manychat.com/hc/en-us/articles/14959510331420-API-Manychat) says Settings > API > "Generate your API Key", and ManyChat's help describes the API key as a Pro feature. That site refused automated reading during our research, so we took this from search-result excerpts of the article. Confirm it in the account.
- The same article warns that refreshing or deleting the token disables everything connected with it. Do not regenerate a token that other integrations use.
- The Profile API (templates) uses a different key and is not needed here.

### What the API can read

| Data | Endpoint | Returns | Stated limit |
|---|---|---|---|
| Account info | `GET /fb/page/getInfo` | id, name, username, timezone, `is_pro` | 100 queries per second |
| Tags | `GET /fb/page/getTags` | id, name | 100 per second |
| Custom user fields | `GET /fb/page/getCustomFields` | id, name, type, description | 100 per second |
| Bot fields | `GET /fb/page/getBotFields` | id, name, type, description, value | 100 per second |
| Growth tools | `GET /fb/page/getGrowthTools` | id, name, type | 100 per second |
| Flows | `GET /fb/page/getFlows` | `ns`, name, `folder_id`, plus folders | 10 per second |
| One subscriber | `GET /fb/subscriber/getInfo?subscriber_id=` | profile fields, `ig_username`, `ig_id`, email, phone, tags, custom fields | 10 per second |
| Find subscribers | `findByName`, `findByCustomField`, `findBySystemField` (email or phone) | at most 100 results for the name and custom field searches | 10 to 50 per second |

### What the API cannot read

- **Flow content.** `getFlows` returns the name, namespace id and folder of each flow. No message text, buttons, triggers, keywords, public replies, delays or conditions. `getGrowthTools` returns a name and a type, not the trigger settings.
- **A list of all subscribers.** There is no list or export endpoint and no pagination parameter anywhere in the spec. Subscribers are read one at a time by id, or found by exact name, custom field value, email or phone.
- **Flow status** (live, stopped, draft), run counts and click counts.

So the API path covers tags, fields, flow names and known subscribers. Flow content comes from path A or from the owner copying it by hand.

### Running the export

```bash
export MANYCHAT_API_TOKEN=...      # set by the owner in their shell, never pasted into a chat
python3 scripts/manychat_export.py --out inventory.json
```

- Every flow is written with `"content_captured": false` and an empty trigger and steps.
- Bot field values are left out unless `--include-bot-field-values` is passed, because they can hold keys or private settings.
- With `--subscriber-ids ids.txt --contacts-out contacts.json` it reads each listed subscriber by id. The contacts file is written with mode 600. It is personal data: keep it local and delete it when the migration is finished.
- The script waits between calls to stay under 10 per second and retries on 429 and 5xx.

## Contacts

What we know, and how sure we are:

- The API has no way to list every contact (**Docs**, above).
- In the run, the ManyChat Contacts page offered these bulk actions: add or remove tag, subscribe or unsubscribe from a sequence, pause or resume automations, set or clear a user field, unsubscribe, delete, "Export IG Custom Audience" and "Export Custom to System Field". No CSV export of contacts was listed (**Run**, observed without selecting or running anything; your plan or account may show other options).
- ManyChat's help has an article "How Can I Export My Contacts Data" (https://help.manychat.com/hc/en-us/articles/14281439451036-How-Can-I-Export-My-Contacts-Data). We could not open it by automated fetch. Read it in a browser before telling the owner what can be exported.
- Zernio creates a contact when a person interacts with the connected account, and can import contacts in bulk if each row has the person's platform identifier (**Docs**, see `zernio-calls.md`). Whether an id from ManyChat is accepted as that identifier is **Test first**: import one known contact and check it resolves to the right conversation.

Tell the owner plainly: plan on tags and contact history staying behind unless a test import works, and decide before the ManyChat plan ends.

## No access at all

The owner can fill in `examples/inventory.example.json` by hand, one flow at a time, copying text out of ManyChat. The rest of the skill works the same from there.
