# Submission handoff

## Project description

Twiggy Genie combines a PostgreSQL-backed food-commerce API, an authenticated
eight-tool MCP server, and a React ordering assistant. The assistant uses the
same MCP tools as external clients. Dietary constraints, user isolation,
budget limits and explicit checkout approvals are enforced in Python.
The UI includes voice input, visible tool activity, a live cart and simulated
order tracking.

## Links

| Item | Value |
| --- | --- |
| Source | https://github.com/s4ndy10/twiggy-genie |
| Web app | Pending public deployment |
| API / evaluation token | `<backend-origin>/api/eval/token` |
| MCP (Streamable HTTP) | `<backend-origin>/mcp` |
| Architecture | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| Validation and evaluation evidence | [comparison.md](comparison.md) |

Replace placeholders with verified HTTPS URLs before submitting. No public
deployment or competition-form submission has been completed.

## Demo sequence

1. Open Profile: Bengaluru, vegetarian, peanut exclusion, ₹500 budget.
2. Search for masala dosa in Genie; show the tool activity and add a dish.
3. Review the cart and confirm in a separate turn.
4. Show Orders and the automatically refreshed delivery status.
5. Use a fresh guest to demonstrate that carts and order history are isolated.
6. Mint an evaluation token and connect an external MCP client to `/mcp`.
7. Demonstrate voice on HTTPS if a Groq key and microphone access are available.

## Release status

- [x] Core coverage comparison documented.
- [x] 69 local tests pass; frontend and Docker builds pass.
- [x] Release-container HTTP/MCP smoke test passes.
- [x] Fresh 40-intent evaluation completed; misses disclosed.
- [ ] Model reliability and remaining evaluation failures reviewed.
- [ ] Public backend, PostgreSQL and frontend deployed.
- [ ] Public URL, checkout, voice and external MCP verified.
- [ ] Public-deployment evaluation artifact recorded.
- [ ] Live links added to README and submission form.
- [ ] Demo recording and final form submitted, if required by the competition.
