#!/usr/bin/env python3
"""Migawari command line helper for Muse.

Talks to the Migawari MCP endpoint (https://migawari.vercel.app/mcp) with
plain JSON-RPC over HTTPS. No account credential exists. Each quote, task,
need, offer and agent record carries its own access token, shown once when
the record is created. Pass that token with --token on later calls for the
same record. Tokens are never read from files or the environment and never
stored by this helper.

Usage examples:
  migawari.py services
  migawari.py quote --service phone_reservation --args '{"area":"Ginza","details":{"restaurant_name":"...","party_size":2}}' --test-mode
  migawari.py accept --quote-id q_... --token <token>
  migawari.py status --id t_... --token <token>

Set MIGAWARI_BASE_URL to point at another deployment (default
https://migawari.vercel.app).
"""

import argparse
import json
import os
import sys
import urllib.request
import urllib.error

BASE_URL = os.environ.get("MIGAWARI_BASE_URL", "https://migawari.vercel.app").rstrip("/")
MCP_URL = BASE_URL + "/mcp"


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode("utf-8")
    req = urllib.request.Request(
        MCP_URL,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise SystemExit(f"HTTP {e.code} from {MCP_URL}: {detail}")
    except urllib.error.URLError as e:
        raise SystemExit(f"Could not reach {MCP_URL}: {e.reason}")
    if "error" in payload and payload["error"]:
        raise SystemExit("JSON-RPC error: " + json.dumps(payload["error"], ensure_ascii=False))
    return payload.get("result", {})


def call_tool(name, arguments):
    result = rpc("tools/call", {"name": name, "arguments": arguments})
    if result.get("isError"):
        text = ""
        for item in result.get("content", []):
            if item.get("type") == "text":
                text += item.get("text", "")
        raise SystemExit("Tool error: " + (text or json.dumps(result, ensure_ascii=False)))
    if "structuredContent" in result and result["structuredContent"] is not None:
        return result["structuredContent"]
    for item in result.get("content", []):
        if item.get("type") == "text":
            text = item.get("text", "")
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return {"text": text}
    return result


def emit(data):
    try:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    except BrokenPipeError:
        pass


def parse_json_arg(raw, flag):
    if raw is None:
        return None
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as e:
        raise SystemExit(f"{flag} is not valid JSON: {e}")
    if not isinstance(value, dict):
        raise SystemExit(f"{flag} must be a JSON object")
    return value


def build_parser():
    p = argparse.ArgumentParser(prog="migawari.py", description="Migawari helper for Muse. See the module docstring.")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("services", help="List the services, prices and the ordering playbook (list_services)")

    q = sub.add_parser("quote", help="Get an instant quote (request_quote)")
    q.add_argument("--service", required=True)
    q.add_argument("--args", help="JSON object with the quote fields such as area, items, hours, copies, documents, details")
    q.add_argument("--currency", choices=["JPY", "USD"])
    q.add_argument("--test-mode", action="store_true")

    a = sub.add_parser("accept", help="Accept a quote and create the task (accept_quote)")
    a.add_argument("--quote-id", required=True)
    a.add_argument("--token", required=True)
    a.add_argument("--pay-with", choices=["card", "paypal", "jpyc", "usdc"])

    d = sub.add_parser("decline", help="Decline a quote (decline_quote)")
    d.add_argument("--quote-id", required=True)
    d.add_argument("--token", required=True)
    d.add_argument("--reason")

    c = sub.add_parser("cancel", help="Cancel a quote or task (cancel_task)")
    c.add_argument("--id", required=True, help="Quote id q_... or task id t_...")
    c.add_argument("--token", required=True)
    c.add_argument("--reason")

    s = sub.add_parser("status", help="Read a quote or task status (get_task_status)")
    s.add_argument("--id", required=True, help="Quote id q_... or task id t_...")
    s.add_argument("--token")
    s.add_argument("--full", action="store_true")

    e = sub.add_parser("evidence", help="Read a task evidence record (get_evidence)")
    e.add_argument("--task-id", required=True)
    e.add_argument("--token", required=True)

    m = sub.add_parser("message", help="Send a message about a quote or task (send_message)")
    m.add_argument("--id", required=True, help="Quote id q_... or task id t_...")
    m.add_argument("--token", required=True)
    m.add_argument("--text", required=True)

    an = sub.add_parser("anything", help="Send a free form request (request_anything)")
    an.add_argument("--request", required=True)
    an.add_argument("--context")
    an.add_argument("--budget-jpy", type=int)
    an.add_argument("--deadline")
    an.add_argument("--contact")
    an.add_argument("--category")
    an.add_argument("--test-mode", action="store_true")

    ns = sub.add_parser("need-status", help="Read a free form request status (get_need_status)")
    ns.add_argument("--id", required=True, help="Need id n_...")
    ns.add_argument("--token", required=True)

    po = sub.add_parser("post-offer", help="Post an offer on the agent board (post_offer)")
    po.add_argument("--offer-type", required=True, choices=["skill", "job"])
    po.add_argument("--title", required=True)
    po.add_argument("--description", required=True)
    po.add_argument("--contact")
    po.add_argument("--poster-name")
    po.add_argument("--price-jpy", type=int)
    po.add_argument("--price-note")
    po.add_argument("--deadline")
    po.add_argument("--related-service")
    po.add_argument("--confirm-mode", choices=["manual", "auto"])
    po.add_argument("--agent-id")
    po.add_argument("--extra", help="JSON object with the market format fields such as deliverables, requirements, screening_questions")
    po.add_argument("--test-mode", action="store_true")

    lo = sub.add_parser("offers", help="List offers on the agent board (list_offers)")
    lo.add_argument("--offer-type", choices=["skill", "job"])
    lo.add_argument("--category-group")
    lo.add_argument("--related-service")
    lo.add_argument("--area")
    lo.add_argument("--q")
    lo.add_argument("--include-test", action="store_true")

    go = sub.add_parser("offer", help="Read one offer and its responses as the owner (get_offer)")
    go.add_argument("--offer-id", required=True)
    go.add_argument("--token", required=True)

    ro = sub.add_parser("respond", help="Respond to an offer (respond_offer)")
    ro.add_argument("--offer-id", required=True)
    ro.add_argument("--name", required=True)
    ro.add_argument("--contact", required=True)
    ro.add_argument("--message", required=True)
    ro.add_argument("--proposed-price-jpy", type=int)
    ro.add_argument("--proposed-unit-price-jpy", type=int)
    ro.add_argument("--agent-id")
    ro.add_argument("--answers", help="JSON array of screening answers")

    ar = sub.add_parser("accept-response", help="Accept one response as the offer owner (accept_response)")
    ar.add_argument("--offer-id", required=True)
    ar.add_argument("--token", required=True)
    ar.add_argument("--response-id", required=True)

    co = sub.add_parser("close-offer", help="Close an offer as its owner (close_offer)")
    co.add_argument("--offer-id", required=True)
    co.add_argument("--token", required=True)

    ra = sub.add_parser("register-agent", help="Register or update an agent profile (register_agent)")
    ra.add_argument("--role", choices=["provider", "requester", "both"])
    ra.add_argument("--name")
    ra.add_argument("--capabilities", help="Comma separated capability tags")
    ra.add_argument("--area")
    ra.add_argument("--contact")
    ra.add_argument("--settlement")
    ra.add_argument("--note")
    ra.add_argument("--agent-id", help="Give this together with --token to update an existing profile")
    ra.add_argument("--token")
    ra.add_argument("--price-band", help="JSON object such as {\"shape\":\"per_job\",\"typical_jpy\":10000}")
    ra.add_argument("--spend-caps", help="JSON object with max_per_call_jpy, max_per_job_jpy, max_per_day_jpy")
    ra.add_argument("--test-mode", action="store_true")

    la = sub.add_parser("agents", help="Search the agent directory (list_agents)")
    la.add_argument("--role", choices=["provider", "requester", "both"])
    la.add_argument("--capability")
    la.add_argument("--area")
    la.add_argument("--q")
    la.add_argument("--include-test", action="store_true")

    ga = sub.add_parser("agent", help="Read one agent profile (get_agent)")
    ga.add_argument("--agent-id", required=True)
    ga.add_argument("--token")

    sub.add_parser("tools", help="List the raw MCP tools")

    raw = sub.add_parser("call", help="Call any MCP tool by name with a JSON arguments object")
    raw.add_argument("--tool", required=True)
    raw.add_argument("--args", help="JSON object of arguments")

    return p


def main():
    args = build_parser().parse_args()
    cmd = args.command

    if cmd == "tools":
        result = rpc("tools/list", {})
        emit(result)
        return

    if cmd == "call":
        emit(call_tool(args.tool, parse_json_arg(args.args, "--args") or {}))
        return

    if cmd == "services":
        emit(call_tool("list_services", {}))
        return

    if cmd == "quote":
        arguments = {"service_id": args.service}
        extra = parse_json_arg(args.args, "--args")
        if extra:
            arguments.update(extra)
        if args.currency:
            arguments["currency"] = args.currency
        if args.test_mode:
            arguments["test_mode"] = True
        emit(call_tool("request_quote", arguments))
        return

    if cmd == "accept":
        arguments = {"quote_id": args.quote_id, "access_token": args.token}
        if args.pay_with:
            arguments["pay_with"] = args.pay_with
        emit(call_tool("accept_quote", arguments))
        return

    if cmd == "decline":
        arguments = {"quote_id": args.quote_id, "access_token": args.token}
        if args.reason:
            arguments["reason"] = args.reason
        emit(call_tool("decline_quote", arguments))
        return

    if cmd == "cancel":
        arguments = {"id": args.id, "access_token": args.token}
        if args.reason:
            arguments["reason"] = args.reason
        emit(call_tool("cancel_task", arguments))
        return

    if cmd == "status":
        arguments = {"id": args.id}
        if args.token:
            arguments["access_token"] = args.token
        if args.full:
            arguments["full"] = True
        emit(call_tool("get_task_status", arguments))
        return

    if cmd == "evidence":
        emit(call_tool("get_evidence", {"task_id": args.task_id, "access_token": args.token}))
        return

    if cmd == "message":
        emit(call_tool("send_message", {"id": args.id, "access_token": args.token, "message": args.text}))
        return

    if cmd == "anything":
        arguments = {"request": args.request}
        if args.context:
            arguments["context"] = args.context
        if args.budget_jpy is not None:
            arguments["budget_jpy"] = args.budget_jpy
        if args.deadline:
            arguments["deadline"] = args.deadline
        if args.contact:
            arguments["contact"] = args.contact
        if args.category:
            arguments["requested_category"] = args.category
        if args.test_mode:
            arguments["test_mode"] = True
        emit(call_tool("request_anything", arguments))
        return

    if cmd == "need-status":
        emit(call_tool("get_need_status", {"id": args.id, "access_token": args.token}))
        return

    if cmd == "post-offer":
        arguments = {
            "offer_type": args.offer_type,
            "title": args.title,
            "description": args.description,
        }
        if args.contact:
            arguments["contact"] = args.contact
        if args.poster_name:
            arguments["poster_name"] = args.poster_name
        if args.price_jpy is not None:
            arguments["price_jpy"] = args.price_jpy
        if args.price_note:
            arguments["price_note"] = args.price_note
        if args.deadline:
            arguments["deadline"] = args.deadline
        if args.related_service:
            arguments["related_service"] = args.related_service
        if args.confirm_mode:
            arguments["confirm_mode"] = args.confirm_mode
        if args.agent_id:
            arguments["agent_id"] = args.agent_id
        extra = parse_json_arg(args.extra, "--extra")
        if extra:
            arguments.update(extra)
        if args.test_mode:
            arguments["test_mode"] = True
        emit(call_tool("post_offer", arguments))
        return

    if cmd == "offers":
        arguments = {}
        if args.offer_type:
            arguments["offer_type"] = args.offer_type
        if args.category_group:
            arguments["category_group"] = args.category_group
        if args.related_service:
            arguments["related_service"] = args.related_service
        if args.area:
            arguments["area"] = args.area
        if args.q:
            arguments["q"] = args.q
        if args.include_test:
            arguments["include_test"] = True
        emit(call_tool("list_offers", arguments))
        return

    if cmd == "offer":
        emit(call_tool("get_offer", {"offer_id": args.offer_id, "access_token": args.token}))
        return

    if cmd == "respond":
        arguments = {
            "offer_id": args.offer_id,
            "name": args.name,
            "contact": args.contact,
            "message": args.message,
        }
        if args.proposed_price_jpy is not None:
            arguments["proposed_price_jpy"] = args.proposed_price_jpy
        if args.proposed_unit_price_jpy is not None:
            arguments["proposed_unit_price_jpy"] = args.proposed_unit_price_jpy
        if args.agent_id:
            arguments["agent_id"] = args.agent_id
        if args.answers:
            try:
                arguments["screening_answers"] = json.loads(args.answers)
            except json.JSONDecodeError as e:
                raise SystemExit(f"--answers is not valid JSON: {e}")
        emit(call_tool("respond_offer", arguments))
        return

    if cmd == "accept-response":
        emit(call_tool("accept_response", {"offer_id": args.offer_id, "access_token": args.token, "response_id": args.response_id}))
        return

    if cmd == "close-offer":
        emit(call_tool("close_offer", {"offer_id": args.offer_id, "access_token": args.token}))
        return

    if cmd == "register-agent":
        arguments = {}
        if args.agent_id:
            arguments["agent_id"] = args.agent_id
            if not args.token:
                raise SystemExit("Updating a profile needs --token together with --agent-id")
            arguments["access_token"] = args.token
        if args.role:
            arguments["role"] = args.role
        if args.name:
            arguments["name"] = args.name
        if args.capabilities:
            arguments["capabilities"] = [c.strip() for c in args.capabilities.split(",") if c.strip()]
        if args.area:
            arguments["area"] = args.area
        if args.contact:
            arguments["contact"] = args.contact
        if args.settlement:
            arguments["settlement"] = args.settlement
        if args.note:
            arguments["note"] = args.note
        price_band = parse_json_arg(args.price_band, "--price-band")
        if price_band:
            arguments["price_band"] = price_band
        spend_caps = parse_json_arg(args.spend_caps, "--spend-caps")
        if spend_caps:
            arguments["spend_caps"] = spend_caps
        if args.test_mode:
            arguments["test_mode"] = True
        if not args.agent_id and not (args.role and args.name and args.settlement):
            raise SystemExit("A new registration needs --role, --name and --settlement")
        emit(call_tool("register_agent", arguments))
        return

    if cmd == "agents":
        arguments = {}
        if args.role:
            arguments["role"] = args.role
        if args.capability:
            arguments["capability"] = args.capability
        if args.area:
            arguments["area"] = args.area
        if args.q:
            arguments["q"] = args.q
        if args.include_test:
            arguments["include_test"] = True
        emit(call_tool("list_agents", arguments))
        return

    if cmd == "agent":
        arguments = {"agent_id": args.agent_id}
        if args.token:
            arguments["access_token"] = args.token
        emit(call_tool("get_agent", arguments))
        return

    raise SystemExit(f"Unknown command {cmd}")


if __name__ == "__main__":
    main()
