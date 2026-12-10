#!/usr/bin/env python3
"""Compare a ManyChat inventory with what was built in Zernio, field by field.

Read-only. It compares two local JSON files and prints every difference, so a
person can approve the build before anything is switched on.

Inputs
  inventory.json   the neutral inventory (references/inventory-schema.md)
  zernio files     one or more JSON files saved from Zernio reads. Accepted:
                     {"automations": [...]}   list comment automations (v1)
                     {"workflows": [...]}     workflows that include nodes and edges
                     {"workflow": {...}}      one workflow read with its graph (v1)
                     {"automation": {...}}    one automation in the unified shape
                     {"data": [...]}          a v2 list of unified automations
                     [ ... ]                  a plain list of any of the above
                   An MCP answer wrapped as {"result": "<json text>"} is unwrapped.

Line labels
  OK          the field matches exactly
  MISMATCH    the field differs. Fix the build, wording is never changed
  NOT BUILT   something in ManyChat has no counterpart in Zernio
  DIFFERENCE  a known platform difference. The owner should know before going live
  UNCHECKED   could not be compared (content not captured, media id unknown)
  EXTRA       exists in Zernio with no ManyChat source
  SKIPPED     a ManyChat flow that is not live and was not built

Exit code 1 when there is any MISMATCH or NOT BUILT, otherwise 0.

Usage:
  python3 diff_inventory_zernio.py inventory.json zernio-comment-automations.json \
      zernio-workflows.json

Standard library only. Python 3.8+.
"""
import argparse
import json
import sys

MATCH_TO_COMMENT_MODE = {"word": "word", "contains": "contains", "exact": "exact"}
MATCH_TO_WORKFLOW_TYPE = {"contains": "contains", "exact": "exact"}
COMMENT_TRIGGERS = {
    "comment": "comment",
    "live_comment": "live_comment",
    "story_reply": "story_reply",
    "story_mention": "story_mention",
}
NO_EQUIVALENT = {
    "new_follower": "Zernio documents no new-follower trigger (see references/feature-map.md)",
}


# ---------------------------------------------------------------- loading

def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def unwrap(data):
    """Unwrap an MCP answer {"result": "<json text>"}."""
    if isinstance(data, dict) and set(data.keys()) == {"result"} and isinstance(data["result"], str):
        try:
            return json.loads(data["result"])
        except ValueError:
            return data
    return data


def normalize_unified_comment(item):
    """Unified automation (kind comment, trigger + graph) to the flat v1 field names."""
    trigger = item.get("trigger") or {}
    right = ((trigger.get("filter") or {}).get("right")) or {}
    nodes = {n.get("id"): n.get("config") or {} for n in (item.get("graph") or {}).get("nodes") or []}
    reply, gate, dm = nodes.get("reply") or {}, nodes.get("gate"), nodes.get("dm") or {}
    door = (trigger.get("type") or "comment.keyword").split(".", 1)
    trigger_name = {"keyword": "comment", "live": "live_comment"}.get(door[-1], "_".join(door))
    flat = {
        "id": item.get("id"),
        "name": item.get("name"),
        "platform": item.get("platform"),
        "trigger": trigger_name,
        "platformPostId": trigger.get("platformPostId"),
        "keywords": right.get("keywords") or [],
        "matchMode": right.get("mode"),
        "commentReply": reply.get("text"),
        "commentReplyVariations": reply.get("variations") or [],
        "dmMessage": dm.get("text"),
        "buttons": dm.get("buttons") or [],
        "clickTag": dm.get("clickTag"),
        "linkTracking": dm.get("linkTracking"),
        "isActive": item.get("status") == "active",
        "_unified": True,
    }
    if gate is not None:
        flat["audience"] = {"tapToUnlock": gate.get("unlock") == "tap"}
        flat["followGate"] = {"message": gate.get("text"), "buttonLabel": gate.get("confirmLabel")}
    return flat


def collect(data, automations, workflows):
    data = unwrap(data)
    if isinstance(data, list):
        for item in data:
            collect(item, automations, workflows)
        return
    if not isinstance(data, dict):
        return
    wrapped = False
    for key in ("automations", "workflows", "data"):
        if isinstance(data.get(key), list):
            wrapped = True
            for item in data[key]:
                collect(item, automations, workflows)
    for key in ("automation", "workflow"):
        if isinstance(data.get(key), dict) and "nodes" not in data:
            wrapped = True
            collect(data[key], automations, workflows)
    if wrapped:
        return
    if "nodes" in data and "edges" in data:
        workflows.append(data)
    elif data.get("kind") == "comment" and "graph" in data:
        automations.append(normalize_unified_comment(data))
    elif "keywords" in data and ("dmMessage" in data or "commentReply" in data):
        automations.append(data)
    elif data.get("kind") == "workflow" and "graph" in data:
        graph = dict(data)
        graph.update(data.get("graph") or {})
        graph.setdefault("platform", data.get("platform"))
        workflows.append(graph)


# ---------------------------------------------------------------- helpers

class Report:
    def __init__(self):
        self.lines = []
        self.counts = {}

    def add(self, label, text):
        self.counts[label] = self.counts.get(label, 0) + 1
        self.lines.append("  %-10s %s" % (label, text))

    def header(self, text):
        self.lines.append("")
        self.lines.append(text)


def show(value, limit=90):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[: limit - 3] + '..."'


def compare_text(report, field, expected, actual):
    if expected == actual:
        report.add("OK", field)
    elif isinstance(expected, str) and isinstance(actual, str) and expected.split() == actual.split():
        report.add("MISMATCH", "%s differs only in spaces or line breaks" % field)
    else:
        report.add("MISMATCH", "%s\n%14sManyChat: %s\n%14sZernio:   %s"
                   % (field, "", show(expected), "", show(actual)))


def key_set(keywords):
    return frozenset(keywords or [])


def split_steps(steps):
    """Steps before the first delay, and the follow-up segments after each delay."""
    main, follow_ups, current = [], [], None
    for step in steps or []:
        if step.get("type") == "delay":
            current = {"minutes": step.get("minutes"), "steps": []}
            follow_ups.append(current)
        elif current is None:
            main.append(step)
        else:
            current["steps"].append(step)
    return main, follow_ups


def describe_follow_up(segment):
    texts = [s.get("text") for s in segment["steps"] if s.get("type") == "message"]
    conditions = [s for s in segment["steps"] if s.get("type") == "condition"]
    parts = ["follow-up %s min after" % segment.get("minutes")]
    if conditions:
        parts.append("only if %s %s" % (conditions[0].get("if"), show(conditions[0].get("tag"))))
    if texts:
        parts.append("text %s" % show(texts[0], 60))
    return ", ".join(parts)


def url_buttons(buttons):
    return [(b.get("title"), b.get("url")) for b in buttons or [] if b.get("url")]


# ---------------------------------------------------------------- matching

def match_comment(flow, automations, used):
    trigger = flow.get("trigger") or {}
    wanted = key_set(trigger.get("keywords"))
    post = trigger.get("post") or {}
    candidates = [
        a for a in automations
        if id(a) not in used
        and (a.get("trigger") or "comment") == COMMENT_TRIGGERS.get(trigger.get("type"))
        and key_set(a.get("keywords")) == wanted
        and (not flow.get("channel") or not a.get("platform") or a.get("platform") == flow.get("channel"))
    ]
    if post.get("scope") == "single":
        bound = [a for a in candidates if a.get("platformPostId")]
        if post.get("media_id"):
            exact = [a for a in bound if str(a.get("platformPostId")) == str(post["media_id"])]
            candidates = exact or ([] if len(bound) != 1 else bound)
        else:
            candidates = bound
    else:
        candidates = [a for a in candidates if not a.get("platformPostId")]
    return candidates[0] if candidates else None


def workflow_trigger(workflow):
    for node in workflow.get("nodes") or []:
        if node.get("type") == "trigger":
            return node.get("config") or {}
    return {}


def match_workflow(flow, workflows, used):
    trigger = flow.get("trigger") or {}
    wanted = key_set(trigger.get("keywords"))
    for workflow in workflows:
        config = workflow_trigger(workflow)
        if id(workflow) in used:
            continue
        if (config.get("triggerType") or "inbound_message") != "inbound_message":
            continue
        if key_set(config.get("keywords")) != wanted:
            continue
        if flow.get("channel") and workflow.get("platform") and workflow["platform"] != flow["channel"]:
            continue
        return workflow
    return None


def ordered_nodes(workflow):
    """Nodes in the order a run reaches them, following edges from the entry node."""
    nodes = {n.get("id"): n for n in workflow.get("nodes") or []}
    edges = {}
    for edge in workflow.get("edges") or []:
        edges.setdefault(edge.get("source"), []).append(edge.get("target"))
    start = workflow.get("entryNodeId")
    if start not in nodes:
        start = next((i for i, n in nodes.items() if n.get("type") == "trigger"), None)
    order, queue, seen = [], [start], set()
    while queue:
        node_id = queue.pop(0)
        if node_id in seen or node_id not in nodes:
            continue
        seen.add(node_id)
        order.append(nodes[node_id])
        queue.extend(edges.get(node_id, []))
    return order


# ---------------------------------------------------------------- diffing

def diff_comment(report, flow, automation):
    trigger = flow.get("trigger") or {}
    post = trigger.get("post") or {}
    report.add("OK", "keywords %s" % show(sorted(trigger.get("keywords") or [])))

    expected_mode = MATCH_TO_COMMENT_MODE.get(trigger.get("match"))
    actual_mode = automation.get("matchMode") or "contains"
    if expected_mode == actual_mode:
        report.add("OK", "match mode %s" % actual_mode)
    else:
        report.add("MISMATCH", "match mode: ManyChat %s, Zernio %s"
                   % (show(trigger.get("match")), show(actual_mode)))

    if trigger.get("exclude_keywords") or automation.get("excludeKeywords"):
        if key_set(trigger.get("exclude_keywords")) == key_set(automation.get("excludeKeywords")):
            report.add("OK", "exclude keywords")
        else:
            report.add("MISMATCH", "exclude keywords: ManyChat %s, Zernio %s"
                       % (show(trigger.get("exclude_keywords")), show(automation.get("excludeKeywords"))))

    if post.get("scope") == "single":
        if not post.get("media_id"):
            report.add("UNCHECKED", "post binding: the inventory has no media_id for %s"
                       % show(post.get("permalink")))
        elif str(automation.get("platformPostId")) == str(post["media_id"]):
            report.add("OK", "bound to post %s" % post["media_id"])
        else:
            report.add("MISMATCH", "post binding: ManyChat media %s, Zernio %s"
                       % (show(post.get("media_id")), show(automation.get("platformPostId"))))
    elif automation.get("platformPostId"):
        report.add("MISMATCH", "ManyChat listens on every post, Zernio is bound to %s"
                   % show(automation.get("platformPostId")))
    else:
        report.add("OK", "listens on every post")

    expected_replies = list(trigger.get("public_replies") or [])
    actual_replies = [r for r in [automation.get("commentReply")] if r] + list(
        automation.get("commentReplyVariations") or [])
    if expected_replies == actual_replies:
        report.add("OK", "public replies (%d)" % len(actual_replies))
    elif sorted(expected_replies) == sorted(actual_replies):
        report.add("OK", "public replies (%d, different order, rotation is random)" % len(actual_replies))
    else:
        report.add("MISMATCH", "public replies\n%14sManyChat: %s\n%14sZernio:   %s"
                   % ("", show(expected_replies, 200), "", show(actual_replies, 200)))

    main, follow_ups = split_steps(flow.get("steps"))
    messages = [s for s in main if s.get("type") == "message"]
    opener = messages[0] if messages and messages[0].get("confirm") else None
    rest = messages[1:] if opener else messages
    delivery = rest[0] if rest else None
    audience = automation.get("audience") or {}
    gate = automation.get("followGate") or {}

    if opener:
        confirm = opener["confirm"]
        if audience.get("tapToUnlock"):
            compare_text(report, "opening DM text (followGate.message)", opener.get("text"), gate.get("message"))
            compare_text(report, "confirm label (followGate.buttonLabel)", confirm.get("title"), gate.get("buttonLabel"))
            if confirm.get("kind") == "quick_reply":
                report.add("DIFFERENCE", "ManyChat sent the confirm step %s as a quick reply. "
                           "Zernio's tapToUnlock sends it as a button" % show(confirm.get("title")))
        else:
            report.add("NOT BUILT", "confirm step %s before the link (no tapToUnlock on the Zernio automation)"
                       % show(confirm.get("title")))
    elif audience.get("tapToUnlock"):
        report.add("EXTRA", "Zernio asks for a confirm tap, ManyChat sent the DM directly")

    if delivery:
        compare_text(report, "DM text (dmMessage)", delivery.get("text"), automation.get("dmMessage"))
        expected_buttons = url_buttons(delivery.get("buttons"))
        actual_buttons = url_buttons(automation.get("buttons"))
        if expected_buttons == actual_buttons:
            report.add("OK", "link buttons (%d), labels and URLs identical" % len(actual_buttons))
        else:
            report.add("MISMATCH", "link buttons\n%14sManyChat: %s\n%14sZernio:   %s"
                       % ("", show(expected_buttons, 300), "", show(actual_buttons, 300)))
    else:
        report.add("UNCHECKED", "the inventory has no message that delivers the link")

    for extra in rest[1:]:
        report.add("NOT BUILT", "additional message %s (a comment automation sends one DM after the confirm tap)"
                   % show(extra.get("text"), 60))

    for step in main:
        if step.get("type") == "question":
            report.add("NOT BUILT", "question step %s (a comment automation cannot ask a question "
                       "between the tap and the link)" % show(step.get("text"), 70))

    tags = [s for s in flow.get("steps") or [] if s.get("type") == "tag"]
    click_tag = automation.get("clickTag")
    if tags:
        tag = tags[0]
        if click_tag == tag.get("tag"):
            report.add("OK", "tag %s" % show(click_tag))
        elif click_tag:
            report.add("MISMATCH", "tag: ManyChat %s, Zernio clickTag %s" % (show(tag.get("tag")), show(click_tag)))
        else:
            report.add("NOT BUILT", "tag %s (no clickTag on the Zernio automation)" % show(tag.get("tag")))
        if click_tag and tag.get("when") == "on_confirm_tap":
            report.add("DIFFERENCE", "ManyChat applied tag %s on the confirm tap. "
                       "Zernio's clickTag applies it when the link is clicked" % show(tag.get("tag")))
        for other in tags[1:]:
            report.add("NOT BUILT", "second tag %s (one clickTag per automation)" % show(other.get("tag")))
    elif click_tag:
        report.add("EXTRA", "Zernio clickTag %s has no ManyChat source" % show(click_tag))

    for segment in follow_ups:
        report.add("NOT BUILT", "%s (comment automations have no follow-up step)" % describe_follow_up(segment))

    state = "ACTIVE" if automation.get("isActive") else "inactive"
    report.add("OK" if not automation.get("isActive") else "DIFFERENCE",
               "Zernio automation %s is %s" % (automation.get("id"), state))


def diff_workflow(report, flow, workflow):
    trigger = flow.get("trigger") or {}
    config = workflow_trigger(workflow)
    report.add("OK", "keywords %s" % show(sorted(trigger.get("keywords") or [])))

    expected_type = MATCH_TO_WORKFLOW_TYPE.get(trigger.get("match"))
    actual_type = config.get("matchType") or "any"
    if expected_type == actual_type:
        report.add("OK", "match type %s" % actual_type)
    elif trigger.get("match") == "word":
        report.add("DIFFERENCE", "ManyChat matched whole words. Workflow triggers offer any, contains, "
                   "exact or regex, Zernio has %s" % show(actual_type))
    else:
        report.add("MISMATCH", "match type: ManyChat %s, Zernio %s" % (show(trigger.get("match")), show(actual_type)))

    nodes = ordered_nodes(workflow)
    sends = [n.get("config") or {} for n in nodes if n.get("type") == "send_message"]
    delays = [(n.get("config") or {}).get("delayMinutes") for n in nodes if n.get("type") == "delay"]
    added_tags = [(n.get("config") or {}).get("tag") for n in nodes if n.get("type") == "add_tag"]
    waits = [n for n in nodes if n.get("type") == "wait_for_reply"]

    pending_delay, message_index, delay_index, question_index = None, 0, 0, 0
    for step in flow.get("steps") or []:
        kind = step.get("type")
        if kind == "delay":
            pending_delay = step.get("minutes")
            if delay_index < len(delays) and delays[delay_index] == pending_delay:
                report.add("OK", "delay %s min" % pending_delay)
            elif delay_index < len(delays):
                report.add("MISMATCH", "delay: ManyChat %s min, Zernio %s min" % (pending_delay, delays[delay_index]))
            delay_index += 1
        elif kind == "message":
            label = "message %d" % (message_index + 1)
            if message_index < len(sends):
                actual = sends[message_index]
                compare_text(report, "%s text" % label, step.get("text"), actual.get("text"))
                expected_buttons = url_buttons(step.get("buttons"))
                actual_buttons = url_buttons(actual.get("buttons"))
                if expected_buttons == actual_buttons:
                    if expected_buttons:
                        report.add("OK", "%s link buttons (%d)" % (label, len(actual_buttons)))
                else:
                    report.add("MISMATCH", "%s link buttons\n%14sManyChat: %s\n%14sZernio:   %s"
                               % (label, "", show(expected_buttons, 300), "", show(actual_buttons, 300)))
            else:
                when = " sent %s min later" % pending_delay if pending_delay is not None else ""
                report.add("NOT BUILT", "%s%s: %s" % (label, when, show(step.get("text"), 70)))
            message_index += 1
            pending_delay = None
        elif kind == "tag":
            if step.get("tag") in added_tags:
                report.add("OK", "tag %s" % show(step.get("tag")))
            else:
                report.add("NOT BUILT", "tag %s (no add_tag node)" % show(step.get("tag")))
        elif kind == "question":
            if question_index < len(waits):
                report.add("OK", "question step has a wait_for_reply node")
            else:
                report.add("NOT BUILT", "question step %s (no wait_for_reply node)" % show(step.get("text"), 70))
            question_index += 1

    for extra in sends[message_index:]:
        report.add("EXTRA", "Zernio message with no ManyChat source: %s" % show(extra.get("text"), 70))

    status = workflow.get("status")
    report.add("OK" if status != "active" else "DIFFERENCE",
               "Zernio workflow %s is %s" % (workflow.get("id"), status))


def run(inventory, automations, workflows):
    report = Report()
    used = set()
    for flow in inventory.get("flows") or []:
        trigger = flow.get("trigger") or {}
        kind = trigger.get("type")
        report.header("%s [%s, %s, ManyChat status %s]"
                      % (flow.get("name"), flow.get("channel"), kind, flow.get("status")))
        if not flow.get("content_captured", True) or not trigger:
            report.add("UNCHECKED", "content not captured (API path gives names only). "
                       "Fill in the trigger and steps, then run again")
            continue
        if kind in COMMENT_TRIGGERS:
            target = match_comment(flow, automations, used)
            if target is not None:
                used.add(id(target))
                diff_comment(report, flow, target)
                continue
        if kind == "dm_keyword":
            target = match_workflow(flow, workflows, used)
            if target is not None:
                used.add(id(target))
                diff_workflow(report, flow, target)
                continue
        reason = NO_EQUIVALENT.get(kind)
        if reason:
            report.add("NOT BUILT", "whole flow: %s" % reason)
        elif flow.get("status") != "live":
            report.add("SKIPPED", "not built, and it is %s in ManyChat. Confirm with the owner that "
                       "it should stay behind" % flow.get("status"))
        else:
            report.add("NOT BUILT", "whole flow: no Zernio automation or workflow with the same "
                       "keywords%s was found" % (" and post" if kind in COMMENT_TRIGGERS else ""))

    leftovers = [a for a in automations if id(a) not in used] + [w for w in workflows if id(w) not in used]
    if leftovers:
        report.header("In Zernio with no ManyChat source")
        for item in leftovers:
            report.add("EXTRA", "%s (%s)" % (item.get("name"), item.get("id")))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compare a ManyChat inventory with what was built in Zernio.")
    parser.add_argument("inventory")
    parser.add_argument("zernio", nargs="+", help="JSON files saved from Zernio reads")
    parser.add_argument("--quiet", action="store_true", help="hide OK lines")
    args = parser.parse_args(argv)

    try:
        inventory = load_json(args.inventory)
        automations, workflows = [], []
        for path in args.zernio:
            collect(load_json(path), automations, workflows)
    except (OSError, ValueError) as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    if not isinstance(inventory, dict) or "flows" not in inventory:
        print("error: %s has no \"flows\" list" % args.inventory, file=sys.stderr)
        return 2

    report = run(inventory, automations, workflows)
    for line in report.lines:
        if args.quiet and line.startswith("  OK "):
            continue
        print(line)
    order = ["OK", "MISMATCH", "NOT BUILT", "DIFFERENCE", "UNCHECKED", "EXTRA", "SKIPPED"]
    print("")
    print("Compared %d ManyChat flows with %d Zernio comment automations and %d workflows."
          % (len(inventory.get("flows") or []), len(automations), len(workflows)))
    print("Summary: " + ", ".join("%s %d" % (k, report.counts.get(k, 0)) for k in order))
    return 1 if report.counts.get("MISMATCH") or report.counts.get("NOT BUILT") else 0


if __name__ == "__main__":
    sys.exit(main())
