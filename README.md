# Twiggy Genie — food ordering demo

Your food on the way

Dataset-backed FastAPI commerce API + Streamable HTTP MCP + browser chat and cart. Uses the **original supplied 120 restaurants, 3,000 dishes and 40 intents** with unchanged IDs. All orders are **simulations**; this is not affiliated with Swiggy.

## Web experience

The responsive homepage supports city and cuisine browsing, restaurant search, lazy-loaded menus, dietary filters, streamed dish suggestions, a live basket with quantity removal, and order history with itemized details. The demo checkout is simulated, limited to one restaurant per order, and always requires explicit confirmation. No payment, delivery address, or real delivery service is connected.

## Quick start

```bash
docker compose up --build
```

Visit http://localhost:8000 ; API docs at http://localhost:8000/docs ; MCP at http://localhost:8000/mcp . Alternatively: `pip install -r requirements.txt && uvicorn app.main:app --reload`.

### Start automatically in VS Code

You can open either the `twiggy-genie` folder (the one containing `app`, `data`, and `requirements.txt`) or the outer `twiggy_genie1` folder. Install dependencies once from the folder you opened with `py -3.11 -m pip install -r requirements.txt`. VS Code's `Run Twiggy Genie` task then starts the local server when you open either folder. Allow automatic tasks if VS Code prompts, then visit http://localhost:8000. Stop it from the task terminal with Ctrl+C.

From the outer `twiggy_genie1` folder, you can also start the server manually:

```powershell
py -3.11 -m uvicorn --app-dir .\twiggy-genie-github-demo\twiggy-genie app.main:app --reload
```

## Free demo deployment (Render)

The included `render.yaml` configures a free native-Python web service, generated API token, `/health` check, and MCP disabled. To deploy, create a new Blueprint in Render and select this GitHub repository; Render reads `render.yaml`. Review the plan before deploying, then use the `onrender.com` URL Render provides after the health check passes.

Free Render services may spin down after 15 minutes without traffic and can take about a minute to start again. Their filesystem is temporary, so the SQLite cart and order data can be lost when the service sleeps, restarts, or redeploys. This free configuration cannot guarantee uninterrupted availability or persistent data through a specific date. Use a paid service with a persistent disk if those guarantees are required.

This is still a public demo: orders are simulations, and the app does not provide production user authentication, real payment, or delivery. Do not enter real personal or payment information.

## API

Bearer header: `Authorization: Bearer local-demo-token` (set `GENIE_API_TOKEN` to change). Cart and orders also need `X-User-ID: demo-user`. Endpoints: `GET /restaurants`, `GET /restaurants/{id}/menu`, `POST /search`, `GET /cart`, `POST /cart/items`, `DELETE /cart`, `POST /orders`, `GET /orders/{id}`, `POST /chat/stream`, `GET /health`.

Example:
```bash
curl -X POST http://localhost:8000/search -H 'Authorization: Bearer local-demo-token' -H 'Content-Type: application/json' -d '{"city":"Mumbai","diet":"veg","exclude_allergens":["peanut"],"max_price":300}'
```

## Limitations / security

**Not production-safe for public deployment.** MCP tools accept user IDs as arguments, without verified per-user identity; put the MCP endpoint behind a trusted OAuth gateway and bind the identity server-side before public exposure. The web frontend uses a hard-coded demo token. No payment integration, actual delivery, address geocoding, or travel-time ETA. Therefore requests for 30-minute delivery return no matches rather than promise an unverifiable ETA. Dataset allergen labels are not a medical safety guarantee; ask restaurant to verify cross-contact. Browser chat uses deterministic rules and SSE; **no real LLM** is configured. Restaurant descriptions are never injected into prompts. Orders require explicit confirmation and are isolated by user ID within the demo's trust model. SQLite needs a persistent disk volume on hosting. Do not present this as a live ordering service.

## GitHub and deployment

Create a new GitHub repo, then from the project directory run `git init && git add . && git commit -m "Initial Genie demo" && git branch -M main && git remote add origin YOUR_REPO_URL && git push -u origin main`. On a Docker-compatible host configure a persistent volume mounted to `/code/storage`, set `GENIE_API_TOKEN`, and do not expose the MCP endpoint to untrusted users until OAuth authorization is implemented. Test locally with `python -m pytest -q`.
