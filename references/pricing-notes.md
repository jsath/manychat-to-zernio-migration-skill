# Pricing notes

Prices change. Everything here is a quote of Zernio's own pages as read on 10 Dec 2026. Open the linked page before telling the owner a number, and never estimate their bill for them: point them to the page and to their own volumes.

## What Zernio's docs say as of 10 Dec 2026

Source: https://docs.zernio.com/pricing

- Social: 2 connected accounts included, then $6, $3 or $1 per account per month, by band.
- Inbox: 10,000 outbound messages per month included, then $1 per 10,000 messages.
- Automations: 2,000 runs per month included, then $2 per 1,000 runs.

Source: https://docs.zernio.com/pricing/automations

- For comment to DM, one run is a DM sent to one commenter. Comments that match nothing, are gated, are skipped or fail are free.
- For inbox flows (workflows), one run is one conversation started through a flow.
- Messages an automation sends also count toward inbox messages.
- Runs of every team member count toward one allowance, which resets on the 1st of the month (UTC).
- From 1 December 2026, with no payment method on file, automations pause once the team reaches 2,000 runs in the month. Skipped replies are logged as skipped and not billed. Adding a card resumes them.

Source: https://docs.zernio.com/pricing/inbox

- Anything received, comment replies and reactions do not count as outbound messages.
- With no card on file, the send that would pass 10,000 messages in the month fails with `403`, code `message_allowance_exceeded`.

## What to do with this

- Before switch-over, ask the owner whether a payment method is on file in Zernio. Without one, a busy keyword can stop answering part way through the month (see `troubleshooting.md`).
- ManyChat's plans and prices are on ManyChat's own pricing page. This skill does not quote them and does not claim a saving.
- The date the ManyChat billing period ends is the practical deadline for the inventory. Read it from ManyChat's billing settings during phase 1.
