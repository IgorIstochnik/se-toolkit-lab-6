#!/usr/bin/env python3
"""
Agent CLI — Task 1: Call an LLM from Code

A simple CLI that connects to an LLM and returns structured JSON.
No tools or agentic loop yet — just the basic plumbing.

Usage:
    uv run agent.py "What does REST stand for?"

Output (stdout):
    {"answer": "...", "tool_calls": []}

All debug/progress output goes to stderr.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx


def print_debug(message: str) -> None:
    """Print debug messages to stderr."""
    print(message, file=sys.stderr)


def load_env_file(filepath: str) -> dict[str, str]:
    """Load environment variables from a .env file."""
    env_vars = {}
    path = Path(filepath)
    if not path.exists():
        return env_vars

    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            env_vars[key] = value
    return env_vars


def get_llm_config() -> dict[str, str]:
    """
    Load LLM configuration from environment variables.
    Checks .env.agent.secret first, then falls back to os.environ.
    """
    # Load from .env.agent.secret if it exists
    env_file_vars = load_env_file(".env.agent.secret")

    # Get config with fallback to os.environ
    config = {
        "api_key": os.environ.get("LLM_API_KEY") or env_file_vars.get("LLM_API_KEY"),
        "api_base": os.environ.get("LLM_API_BASE") or env_file_vars.get("LLM_API_BASE"),
        "model": os.environ.get("LLM_MODEL") or env_file_vars.get("LLM_MODEL"),
    }

    # Validate required fields
    missing = []
    if not config["api_key"]:
        missing.append("LLM_API_KEY")
    if not config["api_base"]:
        missing.append("LLM_API_BASE")
    if not config["model"]:
        missing.append("LLM_MODEL")

    if missing:
        print_debug(
            f"Error: Missing required environment variables: {', '.join(missing)}"
        )
        print_debug(
            "Create .env.agent.secret with LLM_API_KEY, LLM_API_BASE, and LLM_MODEL"
        )
        sys.exit(1)

    return config


def call_llm(question: str, config: dict[str, str], timeout: int = 60) -> str:
    """
    Call the LLM API and return the answer.

    Uses OpenAI-compatible chat completions format.
    """
    api_base = config["api_base"].rstrip("/")
    api_key = config["api_key"]
    model = config["model"]

    url = f"{api_base}/chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    # System prompt for Task 1 — simple, focused on returning a direct answer
    system_prompt = (
        "You are a helpful assistant. Answer the user's question concisely and accurately. "
        "Do not mention that you are an AI or language model. Just provide the answer."
    )

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ],
        "temperature": 0.7,
        "max_tokens": 500,
    }

    print_debug(f"Calling LLM at {url} with model {model}...")

    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()

            data = response.json()

            # Extract the answer from the response
            if "choices" in data and len(data["choices"]) > 0:
                answer = data["choices"][0].get("message", {}).get("content", "")
                if answer:
                    return answer.strip()

            print_debug("Error: No answer in LLM response")
            print_debug(f"Response: {json.dumps(data, indent=2)}")
            sys.exit(1)

    except httpx.TimeoutException:
        print_debug(f"Error: LLM request timed out after {timeout} seconds")
        sys.exit(1)
    except httpx.HTTPStatusError as e:
        print_debug(f"Error: HTTP {e.response.status_code} from LLM API")
        print_debug(f"Response: {e.response.text[:500]}")
        sys.exit(1)
    except httpx.RequestError as e:
        print_debug(f"Error: Failed to connect to LLM API: {e}")
        sys.exit(1)


def main() -> None:
    """Main entry point for the agent CLI."""
    # Parse command-line arguments
    if len(sys.argv) < 2:
        print_debug('Usage: uv run agent.py "<your question>"')
        print_debug('Example: uv run agent.py "What does REST stand for?"')
        sys.exit(1)

    question = " ".join(sys.argv[1:])
    print_debug(f"Question: {question}")

    # Load LLM configuration
    config = get_llm_config()
    print_debug(f"Using model: {config['model']}")

    # Call the LLM and get the answer
    answer = call_llm(question, config)
    print_debug(f"Answer received ({len(answer)} characters)")

    # Build the output structure (Task 1: tool_calls is always empty)
    output = {
        "answer": answer,
        "tool_calls": [],
    }

    # Output valid JSON to stdout (single line)
    print(json.dumps(output))

    # Exit successfully
    sys.exit(0)


if __name__ == "__main__":
    main()
