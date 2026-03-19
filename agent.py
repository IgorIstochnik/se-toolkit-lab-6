#!/usr/bin/env python3
"""
Agent CLI — Task 3: The System Agent

A CLI agent that uses tools (read_file, list_files, query_api) to navigate
the wiki, read source code, and query the deployed backend API.

Usage:
    uv run agent.py "How many items are in the database?"

Output (stdout):
    {"answer": "...", "source": "...", "tool_calls": [...]}

All debug/progress output goes to stderr.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx

# Project root directory (where agent.py is located)
PROJECT_ROOT = Path(__file__).parent


def print_debug(message: str) -> None:
    """Print debug messages to stderr."""
    print(message, file=sys.stderr)


def is_safe_path(path: str) -> bool:
    """
    Check if a path is safe (no directory traversal).

    Security: Rejects absolute paths and paths containing '..'
    """
    # Reject absolute paths
    if path.startswith("/"):
        return False
    # Reject directory traversal attempts
    if ".." in path:
        return False
    # Normalize and verify the path stays within project root
    try:
        resolved = (PROJECT_ROOT / path).resolve()
        return str(resolved).startswith(str(PROJECT_ROOT.resolve()))
    except Exception:
        return False


def read_file(path: str) -> str:
    """
    Read a file from the project repository.

    Args:
        path: Relative path from project root (e.g., 'wiki/git.md')

    Returns:
        File contents as string, or error message if file doesn't exist
    """
    # Security check
    if not is_safe_path(path):
        return f"Error: Invalid path '{path}' - directory traversal not allowed"

    file_path = PROJECT_ROOT / path

    # Check if file exists
    if not file_path.exists():
        return f"Error: File '{path}' does not exist"

    # Check if it's actually a file (not a directory)
    if not file_path.is_file():
        return f"Error: '{path}' is not a file"

    try:
        return file_path.read_text()
    except Exception as e:
        return f"Error: Could not read file '{path}': {e}"


def list_files(path: str) -> str:
    """
    List files and directories in a directory.

    Args:
        path: Relative directory path from project root (e.g., 'wiki')

    Returns:
        Newline-separated list of entries, or error message
    """
    # Security check
    if not is_safe_path(path):
        return f"Error: Invalid path '{path}' - directory traversal not allowed"

    dir_path = PROJECT_ROOT / path

    # Check if directory exists
    if not dir_path.exists():
        return f"Error: Directory '{path}' does not exist"

    # Check if it's actually a directory
    if not dir_path.is_dir():
        return f"Error: '{path}' is not a directory"

    try:
        entries = [entry.name for entry in dir_path.iterdir()]
        return "\n".join(sorted(entries))
    except Exception as e:
        return f"Error: Could not list directory '{path}': {e}"


def query_api(method: str, path: str, body: str | None = None) -> str:
    """
    Call the deployed backend API.

    Args:
        method: HTTP method (GET, POST, PUT, DELETE)
        path: API endpoint path (e.g., '/items/', '/analytics/completion-rate')
        body: Optional JSON request body for POST/PUT requests

    Returns:
        JSON string with status_code and response body
    """
    # Read config from environment variables
    api_base = os.environ.get("AGENT_API_BASE_URL", "http://localhost:42002")
    api_key = os.environ.get("LMS_API_KEY")

    # If LMS_API_KEY not in environment, try to load from .env.docker.secret
    if not api_key:
        env_vars = load_env_file(".env.docker.secret")
        api_key = env_vars.get("LMS_API_KEY")

    if not api_key:
        return "Error: LMS_API_KEY not set in environment variables"

    # Build URL
    url = f"{api_base.rstrip('/')}{path}"

    # Set headers
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    print_debug(f"Querying API: {method} {url}")

    try:
        # Parse body if provided
        json_body = None
        if body:
            try:
                json_body = json.loads(body)
            except json.JSONDecodeError:
                return f"Error: Invalid JSON in body: {body}"

        # Make request
        response = httpx.request(
            method=method,
            url=url,
            headers=headers,
            json=json_body,
            timeout=30,
        )

        # Build result
        result = {
            "status_code": response.status_code,
            "body": response.json() if response.content else response.text,
        }
        return json.dumps(result)

    except httpx.TimeoutException:
        return f"Error: Request timed out after 30 seconds"
    except httpx.ConnectError as e:
        return f"Error: Could not connect to API at {url}: {e}"
    except Exception as e:
        return f"Error: {str(e)}"


def get_tool_schemas() -> list[dict[str, Any]]:
    """
    Get the tool schemas for function calling.

    Returns:
        List of tool definitions in OpenAI function-calling format
    """
    return [
        {
            "name": "read_file",
            "description": "Read a file from the project repository",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path from project root (e.g., 'wiki/git.md')",
                    }
                },
                "required": ["path"],
            },
        },
        {
            "name": "list_files",
            "description": "List files and directories in a directory",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative directory path from project root (e.g., 'wiki')",
                    }
                },
                "required": ["path"],
            },
        },
        {
            "name": "query_api",
            "description": "Call the deployed backend API to query data or check system behavior. Use GET to fetch data, POST to create, PUT to update, DELETE to remove.",
            "parameters": {
                "type": "object",
                "properties": {
                    "method": {
                        "type": "string",
                        "description": "HTTP method: GET (fetch data), POST (create), PUT (update), DELETE (remove)",
                        "enum": ["GET", "POST", "PUT", "DELETE"],
                    },
                    "path": {
                        "type": "string",
                        "description": "API endpoint path starting with / (e.g., '/items/', '/analytics/completion-rate?lab=lab-01')",
                    },
                    "body": {
                        "type": "string",
                        "description": 'Optional JSON request body for POST/PUT (e.g., \'{"key": "value"}\')',
                    },
                },
                "required": ["method", "path"],
            },
        },
    ]


def execute_tool(tool_name: str, args: dict[str, Any]) -> str:
    """
    Execute a tool and return the result.

    Args:
        tool_name: Name of the tool to execute
        args: Arguments for the tool

    Returns:
        Tool result as a string
    """
    if tool_name == "read_file":
        path = args.get("path", "")
        return read_file(path)
    elif tool_name == "list_files":
        path = args.get("path", "")
        return list_files(path)
    elif tool_name == "query_api":
        method = args.get("method", "GET")
        path = args.get("path", "")
        body = args.get("body")
        return query_api(method, path, body)
    else:
        return f"Error: Unknown tool '{tool_name}'"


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


def call_llm_with_tools(
    messages: list[dict[str, Any]],
    config: dict[str, str],
    tools: list[dict[str, Any]],
    timeout: int = 120,
) -> dict[str, Any]:
    """
    Call the LLM API with tool support.

    Args:
        messages: Conversation history (list of message dicts)
        config: LLM configuration (api_key, api_base, model)
        tools: List of tool schemas for function calling
        timeout: Request timeout in seconds

    Returns:
        Raw LLM response data dict
    """
    api_base = config["api_base"].rstrip("/")
    api_key = config["api_key"]
    model = config["model"]

    url = f"{api_base}/chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }

    payload = {
        "model": model,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",  # Let LLM decide whether to use tools
        "temperature": 0.3,  # Lower temperature for more deterministic tool usage
        "max_tokens": 2000,
    }

    print_debug(f"Calling LLM at {url} with model {model}...")

    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()

            data = response.json()

            if "choices" in data and len(data["choices"]) > 0:
                return data

            print_debug("Error: No choices in LLM response")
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


def run_agentic_loop(question: str, config: dict[str, str]) -> dict[str, Any]:
    """
    Run the agentic loop: call LLM, execute tools, repeat until final answer.

    Args:
        question: User's question
        config: LLM configuration

    Returns:
        Dict with answer, source, and tool_calls
    """
    # System prompt for Task 3 — instructs LLM on when to use each tool
    system_prompt = (
        "You are a documentation and system assistant with access to three tools:\n"
        "- list_files: List files in a directory\n"
        "- read_file: Read the contents of a file (use full path like 'wiki/ssh.md')\n"
        "- query_api: Call the deployed backend API (requires method and path)\n\n"
        "To answer questions, choose the right tool:\n"
        "1. For wiki documentation questions → use list_files to find files, then read_file with full path (e.g., 'wiki/ssh.md')\n"
        "2. For system facts (framework, ports, status codes) → use read_file on source code\n"
        "3. For data queries (item counts, scores, analytics) → use query_api with GET method\n"
        "4. For API behavior questions → use query_api to test endpoints\n"
        "5. If query_api returns an error, use read_file to find the bug in source code\n\n"
        "IMPORTANT: Always complete your research before providing the final answer.\n"
        "If you find a relevant file, READ IT first before answering.\n"
        "Only provide the final answer when you have all the information you need.\n\n"
        "When using query_api:\n"
        "- Always specify method (GET, POST, PUT, DELETE) and path (e.g., '/items/')\n"
        "- Use GET /items/ to list all items\n"
        "- Use GET /analytics/completion-rate?lab=lab-01 for analytics\n\n"
        "Source citation format: path/to/file.md#section-anchor\n"
        "The section anchor is the heading text lowercase with hyphens.\n"
        "Example: 'Resolving Merge Conflicts' becomes #resolving-merge-conflicts\n\n"
        "For API queries, mention the endpoint path in your answer.\n"
        "Be efficient - go directly to relevant files. Maximum 10 tool calls."
    )

    # Initialize conversation
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]

    # Get tool schemas
    tools = get_tool_schemas()

    # Track all tool calls for output
    all_tool_calls = []

    # Maximum iterations to prevent infinite loops
    max_iterations = 10

    for iteration in range(max_iterations):
        print_debug(f"\n=== Iteration {iteration + 1}/{max_iterations} ===")

        # Call LLM
        response_data = call_llm_with_tools(messages, config, tools)
        assistant_message = response_data["choices"][0]["message"]

        # Check if LLM wants to call tools
        tool_calls = assistant_message.get("tool_calls", [])

        if not tool_calls:
            # LLM provided final answer
            print_debug("LLM provided final answer")
            answer = assistant_message.get("content", "").strip()

            # Extract source from the answer (look for wiki/...md#... pattern)
            source = extract_source(answer)

            return {"answer": answer, "source": source, "tool_calls": all_tool_calls}

        # Execute tool calls
        print_debug(f"LLM requested {len(tool_calls)} tool call(s)")

        # Add assistant message with tool calls to conversation
        messages.append(assistant_message)

        for tool_call in tool_calls:
            tool_id = tool_call["id"]
            tool_name = tool_call["function"]["name"]
            tool_args = json.loads(tool_call["function"]["arguments"])

            print_debug(f"Executing {tool_name}({tool_args})")

            # Execute the tool
            result = execute_tool(tool_name, tool_args)

            # Record the tool call for output
            all_tool_calls.append(
                {"tool": tool_name, "args": tool_args, "result": result}
            )

            # Add tool result to conversation
            messages.append(
                {"role": "tool", "tool_call_id": tool_id, "content": result}
            )

            print_debug(
                f"Tool result: {result[:200]}..."
                if len(result) > 200
                else f"Tool result: {result}"
            )

    # Max iterations reached
    print_debug("Maximum iterations reached")

    # Return whatever we have
    if all_tool_calls:
        last_result = all_tool_calls[-1]["result"]
        return {
            "answer": f"Maximum tool calls reached. Last result: {last_result[:500]}",
            "source": "",
            "tool_calls": all_tool_calls,
        }

    return {
        "answer": "Could not complete the request within the tool call limit.",
        "source": "",
        "tool_calls": all_tool_calls,
    }


def extract_source(answer: str) -> str:
    """
    Extract source citation from the answer.

    Looks for patterns like:
    - wiki/filename.md#section-anchor
    - wiki/filename.md
    - filename.md#section-anchor (for files like github.md, agent.py, etc.)

    Args:
        answer: The LLM's answer text

    Returns:
        Source path if found, empty string otherwise
    """
    import re

    # Look for wiki/...md#... pattern (full path with anchor)
    pattern = r"wiki/[\w\-/]+\.md#[\w\-]+"
    match = re.search(pattern, answer)

    if match:
        return match.group(0)

    # Look for wiki/...md pattern without anchor
    pattern = r"wiki/[\w\-/]+\.md"
    match = re.search(pattern, answer)

    if match:
        return match.group(0)

    # Look for standalone .md#... pattern (e.g., github.md#protect-a-branch)
    pattern = r"\b[\w\-]+\.md#[\w\-]+"
    match = re.search(pattern, answer)

    if match:
        return match.group(0)

    # Look for standalone .md file (e.g., github.md, agent.py)
    pattern = r"\b[\w\-]+\.md\b"
    match = re.search(pattern, answer)

    if match:
        return match.group(0)

    return ""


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
        print_debug('Example: uv run agent.py "How do you resolve a merge conflict?"')
        sys.exit(1)

    question = " ".join(sys.argv[1:])
    print_debug(f"Question: {question}")

    # Load LLM configuration
    config = get_llm_config()
    print_debug(f"Using model: {config['model']}")

    # Run the agentic loop (Task 2: uses tools)
    result = run_agentic_loop(question, config)

    print_debug(f"\nAnswer received ({len(result['answer'])} characters)")
    print_debug(f"Tool calls made: {len(result['tool_calls'])}")

    # Output valid JSON to stdout (single line)
    print(json.dumps(result))

    # Exit successfully
    sys.exit(0)


if __name__ == "__main__":
    main()
