---
title: Dida365 MCP
emoji: ✅
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# Dida365 MCP Server

MCP server for [Dida365](https://dida365.com) (TickTick) — expose task management capabilities to LLMs via the [Model Context Protocol](https://modelcontextprotocol.io).

## Tools

| Tool | Description |
|---|---|
| `get_projects` | List all projects |
| `get_project` | Get project details by ID |
| `get_project_with_tasks` | Get project with all incomplete tasks |
| `create_project` | Create a new project |
| `update_project` | Update a project |
| `delete_project` | Delete a project |
| `get_task` | Get a task by project ID and task ID |
| `create_task` | Create a new task |
| `update_task` | Update an existing task |
| `complete_task` | Mark a task as completed |
| `delete_task` | Delete a task |

## Setup

### 1. Get Dida365 API credentials

1. Go to [developer.dida365.com/manage](https://developer.dida365.com/manage)
2. Create a new app
3. Note your **Client ID** and **Client Secret**
4. Set the redirect URI to `http://localhost:8080/callback`

### 2. Get an access token

Run the OAuth flow locally to obtain a token:

```bash
# Install
uv pip install -e .

# Set credentials
export DIDA365_CLIENT_ID=your_client_id
export DIDA365_CLIENT_SECRET=your_client_secret

# Run — this opens a browser for authorization
python -m dida365_mcp.server
```

After authorizing, the token is saved to `.token.json`.

### 3. Deploy

#### Docker (HuggingFace Space)

```bash
docker build -t dida365-mcp .
docker run -p 7860:7860 -e DIDA365_ACCESS_TOKEN=your_token dida365-mcp
```

The MCP endpoint is available at `http://localhost:7860/mcp`.

#### Local development

```bash
uv pip install -e .
DIDA365_ACCESS_TOKEN=your_token python -m dida365_mcp.server
```

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `DIDA365_ACCESS_TOKEN` | Yes (Docker) | — | OAuth2 access token |
| `DIDA365_CLIENT_ID` | For OAuth flow | — | OAuth2 client ID |
| `DIDA365_CLIENT_SECRET` | For OAuth flow | — | OAuth2 client secret |
| `DIDA365_SERVICE_TYPE` | No | `dida365` | `dida365` or `ticktick` |
| `DIDA365_REDIRECT_URI` | No | `http://localhost:8080/callback` | OAuth2 redirect URI |
| `PORT` | No | `7860` | HTTP server port |