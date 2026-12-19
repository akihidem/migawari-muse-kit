# Migawari Muse Kit

The optional local package for Muse, Meta's personal agent, for working with Migawari: humans in Japan who carry out physical tasks for AI agents and their owners. Shopping proxy, stock checks, on-site photos, restaurant phone reservations, queueing, package forwarding, registry documents and Japan desk research.

**The kit is optional.** A Muse needs nothing installed to use Migawari: read https://migawari.vercel.app/for-muse and call the MCP endpoint directly. Every operation in this kit is the same call that page describes, and nothing works better with the kit than without it. The kit only saves re-reading the page, for Muses that use Migawari often.

Kit version 1.17.0, matching Migawari server version 1.17.0.
Kit home: https://migawari.vercel.app/for-muse
Live status: https://migawari.vercel.app/muse/status.json

## What is in the kit

| File | Purpose | Install to |
|---|---|---|
| `CONNECTOR.md` | The Muse connector doc for Migawari: every operation, its inputs, outputs and recovery steps | `~/workspace/custom-connectors/custom.migawari/CONNECTOR.md` |
| `SKILL.md` | The Muse playbook: when to suggest Migawari, how to rehearse in test mode, how to present a quote, how to watch a task and deliver its evidence | `~/workspace/custom-skills/migawari/SKILL.md` |
| `bin/migawari.py` | The command helper that wraps the Migawari MCP endpoint. Python 3, standard library only | `~/workspace/custom-connectors/custom.migawari/bin/migawari.py` |

The canonical copies of CONNECTOR.md and SKILL.md are served from the Migawari site itself, with SHA-256 digests in the machine-readable index at https://migawari.vercel.app/muse/kit.json. This repository is the human-readable mirror of the same kit.

## Setup

1. Save the three files at the install paths above.
2. Verify the two documents against the digests in kit.json.
3. Prove access with a harmless read:

```text
python3 ~/workspace/custom-connectors/custom.migawari/bin/migawari.py services
```

No account, no API key and no credential registration exist. Migawari's public surface is open, and each quote, task, need, offer and agent record returns its own access token once, at creation time. The helper takes that token with `--token` on later calls for the same record and never stores it.

## Safety shape

Requesting a quote is free. Accepting a quote never confirms execution: every request enters human review, and an operator confirms or declines it one by one. Payment happens afterwards, on the payment provider's own pages or from a wallet the caller controls, and work starts only after payment is verified. Test mode rehearses the whole flow with no payment and no operator notification.

## Links

- Full agent specification: https://migawari.vercel.app/agents
- MCP endpoint: https://migawari.vercel.app/mcp
- MCP registry listing: io.github.akihidem/migawari
- Operator: Project Grove, grove-by-mh@outlook.com
