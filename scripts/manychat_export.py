#!/usr/bin/env python3
"""Export what the ManyChat public API exposes into a neutral inventory JSON.

What the API gives (https://api.manychat.com/swagger, read 10 Dec 2026):
  page info, tags, custom fields, bot fields, growth tools (id, name, type),
  flows (ns, name, folder_id) and folders.
What it does not give:
  flow content (message text, buttons, triggers, keywords), a list of all
  subscribers, or any pagination. Subscribers can only be read one at a time
  by id, or searched by name, custom field, email or phone.

So this script writes flow NAMES with "content_captured": false. Fill in the
content from the browser path or by hand (see references/manychat-sources.md).

The token is read from the MANYCHAT_API_TOKEN environment variable and is
never printed or written to disk.

Usage:
  export MANYCHAT_API_TOKEN=...        # do not paste it into a chat
  python3 manychat_export.py --out inventory.json
  python3 manychat_export.py --out inventory.json \
      --subscriber-ids ids.txt --contacts-out contacts.json

Standard library only. Python 3.8+.
"""
import argparse
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_BASE_URL = "https://api.manychat.com"
TOKEN_ENV = "MANYCHAT_API_TOKEN"
# The swagger states per-endpoint limits of 10 to 100 queries per second.
# Stay under the lowest one (10/s) for every call.
MIN_INTERVAL_SECONDS = 0.15
SCHEMA_VERSION = "1.0"

PAGE_ENDPOINTS = {
    "info": "/fb/page/getInfo",
    "tags": "/fb/page/getTags",
    "custom_fields": "/fb/page/getCustomFields",
    "bot_fields": "/fb/page/getBotFields",
    "growth_tools": "/fb/page/getGrowthTools",
    "flows": "/fb/page/getFlows",
}
SUBSCRIBER_ENDPOINT = "/fb/subscriber/getInfo"


class ApiError(Exception):
    pass


class Client:
    def __init__(self, token, base_url=DEFAULT_BASE_URL, timeout=30, sleep=time.sleep):
        if not token:
            raise ApiError("No token. Set the %s environment variable." % TOKEN_ENV)
        self._token = token
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._sleep = sleep
        self._last_call = 0.0

    def _redact(self, text):
        return str(text).replace(self._token, "[token hidden]")

    def build_request(self, path, params=None):
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        return urllib.request.Request(
            url,
            method="GET",
            headers={
                "Authorization": "Bearer " + self._token,
                "Accept": "application/json",
                "User-Agent": "manychat-to-zernio-skill",
            },
        )

    def get(self, path, params=None, retries=3):
        request = self.build_request(path, params)
        attempt = 0
        while True:
            wait = MIN_INTERVAL_SECONDS - (time.monotonic() - self._last_call)
            if wait > 0:
                self._sleep(wait)
            self._last_call = time.monotonic()
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    body = response.read().decode("utf-8")
                return parse_envelope(body, path)
            except urllib.error.HTTPError as error:
                body = error.read().decode("utf-8", "replace")
                if error.code in (429, 500, 502, 503, 504) and attempt < retries:
                    attempt += 1
                    self._sleep(2 ** attempt)
                    continue
                raise ApiError(
                    "%s answered HTTP %s: %s"
                    % (path, error.code, self._redact(error_message(body)))
                )
            except urllib.error.URLError as error:
                if attempt < retries:
                    attempt += 1
                    self._sleep(2 ** attempt)
                    continue
                raise ApiError("%s could not be reached: %s" % (path, self._redact(error.reason)))


def error_message(body):
    try:
        data = json.loads(body)
    except ValueError:
        return body[:200]
    if isinstance(data, dict):
        return str(data.get("message") or data)[:300]
    return str(data)[:300]


def parse_envelope(body, path):
    """ManyChat answers {"status": "success", "data": ...}."""
    try:
        data = json.loads(body)
    except ValueError:
        raise ApiError("%s did not return JSON" % path)
    if not isinstance(data, dict) or data.get("status") != "success":
        raise ApiError("%s answered an error: %s" % (path, error_message(body)))
    return data.get("data")


def build_inventory(raw, include_bot_field_values=False, now=None):
    """Turn the raw API answers into the neutral inventory."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    info = raw.get("info") or {}
    flows_data = raw.get("flows") or {}
    folders = {f.get("id"): f.get("name") for f in flows_data.get("folders") or []}

    bot_fields = []
    for field in raw.get("bot_fields") or []:
        item = {
            "id": field.get("id"),
            "name": field.get("name"),
            "type": field.get("type"),
            "description": field.get("description"),
        }
        if include_bot_field_values:
            item["value"] = field.get("value")
        bot_fields.append(item)

    flows = []
    for flow in flows_data.get("flows") or []:
        flows.append(
            {
                "id": flow.get("ns"),
                "name": flow.get("name"),
                "folder": folders.get(flow.get("folder_id")),
                "status": "unknown",
                "channel": "unknown",
                "content_captured": False,
                "trigger": None,
                "steps": [],
            }
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "source": {
            "tool": "manychat",
            "captured_via": "api",
            "captured_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "account": {
                "name": info.get("name"),
                "username": info.get("username"),
                "timezone": info.get("timezone"),
                "is_pro": info.get("is_pro"),
            },
            "notes": [
                "Flow names only. The ManyChat API does not return flow content, "
                "triggers or keywords. Capture them through the browser path or by hand."
            ],
        },
        "tags": [{"id": t.get("id"), "name": t.get("name")} for t in raw.get("tags") or []],
        "custom_fields": [
            {
                "id": f.get("id"),
                "name": f.get("name"),
                "type": f.get("type"),
                "description": f.get("description"),
            }
            for f in raw.get("custom_fields") or []
        ],
        "bot_fields": bot_fields,
        "growth_tools": [
            {"id": g.get("id"), "name": g.get("name"), "type": g.get("type")}
            for g in raw.get("growth_tools") or []
        ],
        "flows": flows,
    }


CONTACT_KEYS = (
    "id", "name", "first_name", "last_name", "ig_username", "ig_id", "email",
    "phone", "whatsapp_phone", "subscribed", "last_interaction", "optin_email",
    "optin_phone",
)


def build_contact(subscriber):
    contact = {key: subscriber.get(key) for key in CONTACT_KEYS}
    contact["tags"] = [
        t.get("name") if isinstance(t, dict) else t for t in subscriber.get("tags") or []
    ]
    contact["custom_fields"] = [
        {"name": f.get("name"), "type": f.get("type"), "value": f.get("value")}
        for f in subscriber.get("custom_fields") or []
        if isinstance(f, dict)
    ]
    return contact


def write_private(path, data):
    """Write JSON readable by the owner only (contacts are personal data)."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    with os.fdopen(os.open(path, flags, 0o600), "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.chmod(path, 0o600)


def read_ids(path):
    with open(path, encoding="utf-8") as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", required=True, help="inventory JSON to write")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--subscriber-ids", help="text file, one ManyChat subscriber id per line")
    parser.add_argument("--contacts-out", help="where to write the subscribers read by id")
    parser.add_argument(
        "--include-bot-field-values",
        action="store_true",
        help="also write bot field values (they can hold keys or private settings)",
    )
    args = parser.parse_args(argv)

    if bool(args.subscriber_ids) != bool(args.contacts_out):
        parser.error("--subscriber-ids and --contacts-out go together")

    try:
        client = Client(os.environ.get(TOKEN_ENV, "").strip(), args.base_url)
        raw = {}
        for key, path in PAGE_ENDPOINTS.items():
            raw[key] = client.get(path)
            count = len(raw[key]) if isinstance(raw[key], list) else ""
            print("read %s %s" % (path, count))
        inventory = build_inventory(raw, args.include_bot_field_values)
        write_private(args.out, inventory)
        print(
            "wrote %s: %d flow names (no content), %d tags, %d custom fields, "
            "%d bot fields, %d growth tools"
            % (
                args.out,
                len(inventory["flows"]),
                len(inventory["tags"]),
                len(inventory["custom_fields"]),
                len(inventory["bot_fields"]),
                len(inventory["growth_tools"]),
            )
        )

        if args.subscriber_ids:
            contacts, failed = [], []
            for subscriber_id in read_ids(args.subscriber_ids):
                try:
                    data = client.get(SUBSCRIBER_ENDPOINT, {"subscriber_id": subscriber_id})
                    contacts.append(build_contact(data or {}))
                except ApiError as error:
                    failed.append({"id": subscriber_id, "error": str(error)})
            write_private(args.contacts_out, {"contacts": contacts, "failed": failed})
            print(
                "wrote %s: %d contacts, %d failed (file mode 600, personal data)"
                % (args.contacts_out, len(contacts), len(failed))
            )
    except ApiError as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
