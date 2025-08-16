# How to Register an MCP Server Bundle in Matrix Hub

This guide explains how to register a versioned, distributable server bundle with Matrix Hub. The goal is to give the Hub a self-contained package and an "install plan," allowing it to deploy and run the server without needing a live endpoint in advance.

-----

## 1\. The Concept: From Live Server to Distributable Bundle

Instead of starting a server manually and telling the Hub where it is, our new workflow follows these steps:

1.  **Package**: We bundle the server's code, `runner.json`, and dependencies into a versioned `.zip` file.
2.  **Plan**: We generate a corresponding `install-plan.json` that tells the Hub how to download, verify, and install this bundle.
3.  **Host**: We upload the `.zip` bundle to a stable URL (like GitHub Releases).
4.  **Register**: We send the `install-plan.json` to the Hub.

The Hub now has everything it needs to deploy and manage the server's lifecycle automatically.

-----

## 2\. Prerequisites

  * A running Matrix Hub instance.
  * You have generated the release bundles using `make build` or by pushing a git tag to trigger the GitHub Actions workflow.
  * The generated `.zip` bundle (e.g., `dist/hello-mcp-sse-0.1.0.zip`) is hosted at a URL that your Matrix Hub instance can access.

-----

## 3\. The Install Plan

The `make build` command or the CI workflow automatically creates an install plan for each server type. This file is the "blueprint" you will send to the Hub.

For example, `dist/hello-mcp-sse-0.1.0.plan.json` will look like this:

```json
{
  "artifacts": [
    {
      "url": "https://github.com/ruslanmv/mcp-template/releases/download/v0.1.0/hello-mcp-sse-0.1.0.zip",
      "path": "bundle.zip",
      "sha256": "a1b2c3d4e5f6..."
    }
  ],
  "files": [
    {
      "path": "runner.json",
      "content": "{\"schema_version\": 1, \"type\": \"python\", ...}"
    }
  ],
  "results": []
}
```

-----

## 4\. Register the Bundle in Matrix Hub

You can now register this plan with the Hub using its `/catalog/install` API endpoint.

### **Step 4.1: Set Up Your Environment**

Export the Hub base URL and your admin token.

```bash
# Must include http:// or https://
export HUB_URL='http://127.0.0.1:7300'
export ADMIN_TOKEN='ey...'

# (Optional) Quick health check
curl -s "$HUB_URL/health" || true
```

### **Step 4.2: Register via `curl`**

This command reads your generated `install-plan.json`, wraps it in the required API payload, and sends it to the Hub.

Run this from your project's root directory:

```bash
# Define variables for the server ID and the plan file path
ID="hello-sse-server"
PLAN_FILE="dist/hello-mcp-sse-0.1.0.plan.json"

# Use jq to construct the JSON body
BODY=$(jq -n \
  --arg id "$ID" \
  --arg target "$ID" \
  --argfile plan "$PLAN_FILE" \
  '{id: $id, target: $target, plan: $plan}')

# Send the request to the Hub
curl -X POST "$HUB_URL/catalog/install" \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d "$BODY"
```

The `target` field is typically the same as the `id` and acts as the default alias for the installed server.

-----

## 5\. Verification

Check if the Hub successfully registered your server bundle.

```bash
curl -s "$HUB_URL/catalog/search?q=hello" \
  -H "Authorization: Bearer $ADMIN_TOKEN" | jq
```

You should see your `hello-sse-server` returned in the search results. The Hub is now aware of your server and has the plan to deploy it on demand.

-----

## 6\. Common Gotchas

  * **Hub Cannot Access URL**: The `.zip` file's URL in the install plan must be reachable from the machine or container where Matrix Hub is running. `localhost` URLs will not work if the Hub is in Docker.
  * **SHA256 Mismatch**: If the hosted `.zip` file changes after you generate the plan, the Hub's installation will fail with a security error. Always use a plan generated from the exact same build as the uploaded artifact.
  * **Missing Wrapper Fields**: The `/catalog/install` API requires an `id` and `target` alongside the `plan` object. The `jq` command above constructs this wrapper correctly.
  * **Wrong Working Directory**: If `curl` or `jq` can't find the `.plan.json` file, the command will fail. Ensure you are running the commands from your project's root directory.