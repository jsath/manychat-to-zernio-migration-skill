#!/usr/bin/env python3
"""Find keyword collisions before and during a ManyChat to Zernio switch-over.

Instagram allows one private reply per comment. If two automations answer the
same comment, one of them fails or the person gets two replies. This script
reads local JSON only and reports:

  LIVE IN BOTH  a keyword that is live in ManyChat (per the inventory) and
                active in Zernio at the same time. Never leave this standing.
  COLLISION     two live ManyChat flows, or two active Zernio automations,
                that can answer the same comment or DM.
  OVERLAP       keywords that can both match one comment under "contains"
                matching, or an every-post flow sharing a keyword with a
                single-post flow. Decide which one should answer.
  LIMIT         a value Zernio's docs say it refuses (button label over 20
                characters, more than 3 buttons, DM over 640 characters with
                buttons, more than 5 extra public replies).

The inventory is a snapshot. Re-read ManyChat status before trusting a clean
result during switch-over.

Exit code 1 when there is any LIVE IN BOTH or COLLISION, otherwise 0.

Usage:
  python3 keyword_collisions.py inventory.json
  python3 keyword_collisions.py inventory.json --zernio zernio-comment-automations.json zernio-workflows.json

Standard library only. Python 3.8+.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diff_inventory_zernio import collect, load_json, workflow_trigger  # noqa: E402

COMMENT_KINDS = ("comment", "live_comment", "story_reply")


def source_entries(inventory):
    """One entry per live ManyChat flow that has keywords."""
    entries = []
    for flow in inventory.get("flows") or []:
        trigger = flow.get("trigger") or {}
        if flow.get("status") != "live" or not trigger.get("keywords"):
            continue
        post = trigger.get("post") or {}
        entries.append({
            "where": "ManyChat",
            "name": flow.get("name"),
            "channel": flow.get("channel"),
            "door": "comment" if trigger.get("type") in COMMENT_KINDS else trigger.get("type"),
            "match": trigger.get("match") or "contains",
            "keywords": list(trigger["keywords"]),
            "post": str(post.get("media_id") or post.get("permalink")) if post.get("scope") == "single" else None,
        })
    return entries


def zernio_entries(automations, workflows):
    """One entry per active Zernio comment automation or workflow with keywords."""
    entries = []
    for automation in automations:
        if not automation.get("isActive") or not automation.get("keywords"):
            continue
        base = {
            "where": "Zernio",
            "name": automation.get("name"),
            "channel": automation.get("platform"),
            "match": automation.get("matchMode") or "contains",
            "keywords": list(automation["keywords"]),
        }
        entries.append(dict(base, door="comment",
                            post=str(automation["platformPostId"]) if automation.get("platformPostId") else None))
        if automation.get("alsoMatchInDms"):
            entries.append(dict(base, door="dm_keyword", post=None))
    for workflow in workflows:
        config = workflow_trigger(workflow)
        if workflow.get("status") != "active" or not config.get("keywords"):
            continue
        trigger_type = config.get("triggerType") or "inbound_message"
        if trigger_type not in ("inbound_message", "comment"):
            continue
        comment = config.get("comment") or {}
        entries.append({
            "where": "Zernio",
            "name": workflow.get("name"),
            "channel": workflow.get("platform"),
            "door": "comment" if trigger_type == "comment" else "dm_keyword",
            "match": config.get("matchType") or "contains",
            "keywords": list(config["keywords"]),
            "post": str(comment["platformPostId"]) if comment.get("platformPostId") else None,
        })
    return entries


def same_place(a, b):
    """Could both entries see the same comment or DM?"""
    if a["door"] != b["door"]:
        return False
    if a.get("channel") and b.get("channel") and a["channel"] != b["channel"]:
        return False
    if a["door"] != "comment":
        return True
    return a["post"] is None or b["post"] is None or a["post"] == b["post"]


def shared_keywords(a, b):
    """Keywords that are the same once case is ignored."""
    lowered = {k.lower() for k in b["keywords"]}
    return sorted({k.lower() for k in a["keywords"]} & lowered)


def contained_keywords(a, b):
    """Pairs where a 'contains' keyword of one sits inside a keyword of the other."""
    pairs = []
    for first, second in ((a, b), (b, a)):
        if first["match"] != "contains":
            continue
        for short in first["keywords"]:
            for long in second["keywords"]:
                if short.lower() != long.lower() and short.lower() in long.lower():
                    pairs.append((short, long))
    return pairs


def limit_checks(inventory):
    problems = []
    for flow in inventory.get("flows") or []:
        trigger = flow.get("trigger") or {}
        name = flow.get("name")
        if len(trigger.get("public_replies") or []) > 6:
            problems.append("%s: %d public replies, Zernio takes commentReply plus up to 5 variations"
                            % (name, len(trigger["public_replies"])))
        for step in flow.get("steps") or []:
            if step.get("type") != "message":
                continue
            buttons = step.get("buttons") or []
            labels = [b.get("title") or "" for b in buttons]
            confirm = step.get("confirm") or {}
            if confirm.get("title"):
                labels.append(confirm["title"])
            for label in labels:
                if len(label) > 20:
                    problems.append("%s: button label %r is %d characters, the limit is 20"
                                    % (name, label, len(label)))
            if len(buttons) > 3:
                problems.append("%s: %d buttons on one message, the limit is 3" % (name, len(buttons)))
            if (buttons or confirm) and len(step.get("text") or "") > 640:
                problems.append("%s: a message with buttons is %d characters, the limit is 640"
                                % (name, len(step["text"])))
    return problems


def find(entries_a, entries_b=None):
    """Compare every pair once. With entries_b, compare across the two lists."""
    exact, overlap = [], []
    if entries_b is None:
        pairs = [(a, b) for i, a in enumerate(entries_a) for b in entries_a[i + 1:]]
    else:
        pairs = [(a, b) for a in entries_a for b in entries_b]
    for a, b in pairs:
        if not same_place(a, b):
            continue
        shared = shared_keywords(a, b)
        if shared:
            if a["door"] == "comment" and (a["post"] is None) != (b["post"] is None) and entries_b is None:
                overlap.append((a, b, "keyword %s on every post and on one post" % ", ".join(shared)))
            else:
                exact.append((a, b, ", ".join(shared)))
        for short, long in contained_keywords(a, b):
            overlap.append((a, b, "'contains' keyword %r also matches comments with %r" % (short, long)))
    return exact, overlap


def main(argv=None):
    parser = argparse.ArgumentParser(description="Keyword collision check for a ManyChat to Zernio switch-over.")
    parser.add_argument("inventory")
    parser.add_argument("--zernio", nargs="+", default=[], help="JSON files saved from Zernio reads")
    args = parser.parse_args(argv)

    try:
        inventory = load_json(args.inventory)
        automations, workflows = [], []
        for path in args.zernio:
            collect(load_json(path), automations, workflows)
    except (OSError, ValueError) as error:
        print("error: %s" % error, file=sys.stderr)
        return 2

    source = source_entries(inventory)
    built = zernio_entries(automations, workflows)
    serious = 0

    live_both, cross_overlap = find(source, built) if built else ([], [])
    for a, b, words in live_both:
        serious += 1
        print("LIVE IN BOTH  %s (%s): ManyChat %r and Zernio %r" % (words, a["door"], a["name"], b["name"]))
    for label, entries in (("ManyChat", source), ("Zernio", built)):
        exact, overlap = find(entries)
        for a, b, words in exact:
            serious += 1
            print("COLLISION     %s (%s) in %s: %r and %r" % (words, a["door"], label, a["name"], b["name"]))
        for a, b, why in overlap:
            print("OVERLAP       in %s: %r and %r: %s" % (label, a["name"], b["name"], why))
    for a, b, why in cross_overlap:
        print("OVERLAP       ManyChat %r and Zernio %r: %s" % (a["name"], b["name"], why))
    for problem in limit_checks(inventory):
        print("LIMIT         %s" % problem)

    print("")
    print("Checked %d live ManyChat flows with keywords and %d active Zernio automations or workflows."
          % (len(source), len(built)))
    if not args.zernio:
        print("No Zernio files given, so LIVE IN BOTH was not checked.")
    print("Serious findings: %d" % serious)
    return 1 if serious else 0


if __name__ == "__main__":
    sys.exit(main())
