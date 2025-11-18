#!/bin/bash

# Change to script directory
cd "$(dirname "$0")"

# Load .env file
set -a
source .env
set +a

# Start the MCP server
exec python3 -m mcp_server.server
