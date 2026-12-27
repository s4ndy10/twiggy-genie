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
| Web app | https://twiggy-genie-pi-navy.vercel.app |
| API / evaluation token | `POST https://twiggy-genie-pi-navy.vercel.app/api/eval/token` |
| MCP (Streamable HTTP) | https://twiggy-genie-pi-navy.vercel.app/mcp |
| Architecture | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| Validation and evaluation evidence | [README](../README.md#verification-and-evaluations) |

The public deployment is verified. Competition-form submission has not
been completed.

## Demo sequence

1. Open Profile: Bengaluru, vegetarian, peanut exclusion, ₹500 budget.
2. Search for masala dosa in Genie; show the tool activity and add a dish.
3. Review the cart and confirm in a separate turn.
4. Show Orders and the automatically refreshed delivery status.
5. Use a fresh guest to demonstrate that carts and order history are isolated.
6. Mint an evaluation token and connect an external MCP client to `/mcp`.
7. Demonstrate voice on HTTPS if a Groq key and microphone access are available.

## Release status

- [x] 94 local tests pass; frontend and Vercel builds pass.
- [x] Release-container HTTP/MCP smoke test passes.
- [x] Fresh 40-intent evaluation completed; misses disclosed.
- [x] Public backend, PostgreSQL and frontend deployed.
- [x] Public URL, checkout, chat history and external MCP verified.
- [x] Public-deployment evaluation artifact recorded: 33/40, zero detected violations.
- [x] Live links added to README.
- [x] Public repository verified and existing history scanned with Gitleaks (no leaks detected).
- [x] Fresh isolated browser context verified guest access and dish search.
- [x] Speech playback, Hinglish, group baskets and time-of-day suggestions implemented.
- [ ] Remaining seven evaluation misses resolved.
- [ ] Voice tested with a real microphone on the live deployment.
- [ ] Live links entered into the submission form.
- [ ] Demo recording and final form submitted, if required by the competition.
