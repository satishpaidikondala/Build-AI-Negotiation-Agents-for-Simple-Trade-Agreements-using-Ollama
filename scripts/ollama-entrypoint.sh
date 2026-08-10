#!/bin/sh
set -e

MODEL="${OLLAMA_MODEL:-llama3}"

# Start the ollama server in the background.
ollama serve &
SERVE_PID=$!

# Wait until the server is ready before talking to it.
until ollama list >/dev/null 2>&1; do
  sleep 2
done

# Make sure the configured model is downloaded (best effort).
if ! ollama pull "$MODEL"; then
  echo "Warning: could not pull model '$MODEL'. Requests may fail until a model is available."
fi

# Keep the server running in the foreground.
wait "$SERVE_PID"
