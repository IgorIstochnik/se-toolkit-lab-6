# Agent Architecture

## Overview

This agent implements an **agentic loop** that uses tools to navigate the project wiki, read source code, and query the deployed backend API to answer questions with proper source citations.

---

## Architecture

```
┌─────────────┐
│   User      │
│  Question   │
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────────┐
│         Agentic Loop                    │
│                                         │
│  1. Send question + tools to LLM        │
│  2. LLM decides to call tools           │
│  3. Execute tools, get results          │
│  4. Send results back to LLM            │
│  5. Repeat until final answer           │
│                                         │
└──────────────┬──────────────────────────┘
               │
               ▼
┌──────────────────────────────────────┐
│         JSON Output                  │
│  {                                   │
│    "answer": "...",                  │
│    "source": "wiki/file.md#section", │
│    "tool_calls": [...]               │
│  }                                   │
└──────────────────────────────────────┘
```

---

## Tools

The agent has three tools for navigating files and querying the API:

### `read_file`

**Purpose:** Read the contents of a file from the project repository.

**Parameters:**

- `path` (string, required): Relative path from project root

**Example:**

```json
{"tool": "read_file", "args": {"path": "wiki/git-workflow.md"}}
```

**Security:**

- Rejects absolute paths (must be relative)
- Rejects paths containing `..` (directory traversal prevention)
- Verifies resolved path stays within project root

### `list_files`

**Purpose:** List files and directories in a directory.

**Parameters:**

- `path` (string, required): Relative directory path from project root

**Example:**

```json
{"tool": "list_files", "args": {"path": "wiki"}}
```

**Security:**

- Same path validation as `read_file`
- Only allows directories within project root

### `query_api` (Task 3)

**Purpose:** Call the deployed backend API to query data or check system behavior.

**Parameters:**

- `method` (string, required): HTTP method (GET, POST, PUT, DELETE)
- `path` (string, required): API endpoint path (e.g., `/items/`, `/analytics/completion-rate`)
- `body` (string, optional): JSON request body for POST/PUT requests

**Example:**

```json
{"tool": "query_api", "args": {"method": "GET", "path": "/items/"}}
```

**Authentication:**

- Uses `LMS_API_KEY` from environment variables or `.env.docker.secret`
- Sends `Authorization: Bearer <LMS_API_KEY>` header

**Returns:**

- JSON string with `status_code` and `body`

**Security:**

- 30-second timeout to prevent hanging
- Graceful error handling for network issues

---

## Environment Variables

The agent reads configuration from environment variables:

| Variable | Purpose | Source |
|----------|---------|--------|
| `LLM_API_KEY` | LLM provider authentication | `.env.agent.secret` or env |
| `LLM_API_BASE` | LLM API endpoint | `.env.agent.secret` or env |
| `LLM_MODEL` | Model name | `.env.agent.secret` or env |
| `LMS_API_KEY` | Backend API authentication | `.env.docker.secret` or env |
| `AGENT_API_BASE_URL` | Backend API base URL | Environment (default: `http://localhost:42002`) |

This design allows the autochecker to inject its own credentials during evaluation.

---

## Agentic Loop

### Flow

1. **Initialize conversation** with system prompt + user question
2. **Call LLM** with tool schemas
3. **Check response:**
   - If `tool_calls` present → execute tools, append results, go to step 2
   - If no `tool_calls` → extract answer and source, return output
4. **Limit:** Maximum 10 iterations to prevent infinite loops

### Message Format

**Initial request:**

```python
messages = [
    {"role": "system", "content": SYSTEM_PROMPT},
    {"role": "user", "content": question}
]
```

**After tool execution:**

```python
# Add assistant message with tool calls
messages.append({
    "role": "assistant",
    "content": None,
    "tool_calls": [...]
})

# Add each tool result
for result in tool_results:
    messages.append({
        "role": "tool",
        "tool_call_id": result.id,
        "content": result.output
    })
```

### System Prompt

The system prompt instructs the LLM to:

1. Choose the right tool for each question type
2. Complete research before providing final answers
3. Use full file paths (e.g., `wiki/ssh.md`)
4. Cite sources using `path/to/file.md#section-anchor` format
5. Be efficient (max 10 tool calls)

**Tool selection guide:**

- Wiki documentation → `list_files` + `read_file`
- System facts (framework, ports) → `read_file` on source code
- Data queries (item counts, scores) → `query_api` with GET
- API behavior → `query_api` to test endpoints
- API errors → `read_file` to find bugs in source code

---

## Tool Schemas (Function Calling)

Tool schemas are defined in OpenAI-compatible format:

```python
{
    "name": "query_api",
    "description": "Call the deployed backend API to query data or check system behavior",
    "parameters": {
        "type": "object",
        "properties": {
            "method": {
                "type": "string",
                "description": "HTTP method: GET, POST, PUT, DELETE",
                "enum": ["GET", "POST", "PUT", "DELETE"]
            },
            "path": {
                "type": "string",
                "description": "API endpoint path (e.g., '/items/')"
            },
            "body": {
                "type": "string",
                "description": "Optional JSON request body"
            }
        },
        "required": ["method", "path"]
    }
}
```

The LLM uses these schemas to:

- Understand what tools are available
- Know what parameters each tool expects
- Return structured tool call requests

---

## Path Security

All path inputs are validated using `is_safe_path()`:

```python
def is_safe_path(path: str) -> bool:
    # Reject absolute paths
    if path.startswith('/'):
        return False
    # Reject directory traversal
    if '..' in path:
        return False
    # Verify path stays within project root
    resolved = (PROJECT_ROOT / path).resolve()
    return str(resolved).startswith(str(PROJECT_ROOT))
```

This prevents:

- Reading files outside the project (`/etc/passwd`)
- Directory traversal (`../../.env`)
- Absolute path attacks

---

## Output Format

```json
{
  "answer": "There are 44 items in the database.",
  "source": "wiki/git-workflow.md#resolving-merge-conflicts",
  "tool_calls": [
    {
      "tool": "query_api",
      "args": {"method": "GET", "path": "/items/"},
      "result": "{\"status_code\": 200, \"body\": [...]}"
    }
  ]
}
```

### Fields

- `answer` (string): The LLM's answer to the question
- `source` (string): Wiki/file path with section anchor (optional for API queries)
- `tool_calls` (array): All tool calls made during the agentic loop

---

## Implementation Details

### Key Functions

| Function | Purpose |
|----------|---------|
| `is_safe_path()` | Validate path security |
| `read_file()` | Read a file from the project |
| `list_files()` | List directory contents |
| `query_api()` | Call the backend API with authentication |
| `get_tool_schemas()` | Return tool definitions for LLM |
| `execute_tool()` | Execute a tool by name |
| `call_llm_with_tools()` | Call LLM API with tool support |
| `run_agentic_loop()` | Main agentic loop logic |
| `extract_source()` | Parse source citation from answer |

### Dependencies

- `httpx`: HTTP client for LLM API and backend API requests
- `pathlib`: Safe path manipulation
- `json`: Tool argument parsing and output
- `re`: Source citation extraction

---

## Usage

```bash
# Ask a wiki question
uv run agent.py "How do you resolve a merge conflict?"

# Ask a system question
uv run agent.py "What Python web framework does the backend use?"

# Ask a data query
uv run agent.py "How many items are in the database?"

# Run the benchmark
uv run run_eval.py
```

---

## Testing

### Regression Tests

Run tests with:

```bash
uv run pytest tests/test_agent.py -v
```

Tests cover:

1. Wiki documentation questions (`read_file` usage)
2. Directory listing questions (`list_files` usage)
3. Database queries (`query_api` usage)
4. Source code questions (`read_file` usage)

### Benchmark Results

The agent is evaluated against 10 local questions plus hidden autochecker questions:

- Wiki lookup (branch protection, SSH)
- System facts (framework, status codes)
- Data queries (item count, analytics)
- Bug diagnosis (ZeroDivisionError, TypeError)
- Reasoning (request lifecycle, ETL idempotency)

---

## Lessons Learned (Task 3)

### Challenge 1: LLM Premature Answers

**Problem:** The LLM would provide conversational answers before completing tool calls (e.g., "Let me read ssh.md" without actually reading it).

**Solution:** Updated system prompt to emphasize "Always complete your research before providing the final answer. If you find a relevant file, READ IT first before answering."

### Challenge 2: Path Confusion

**Problem:** The LLM would try to read `ssh.md` instead of `wiki/ssh.md` after listing the wiki directory.

**Solution:** Added explicit guidance in system prompt: "use full path like 'wiki/ssh.md'" and "use list_files to find files, then read_file with full path".

### Challenge 3: Environment Variable Loading

**Problem:** `LMS_API_KEY` wasn't available when the autochecker runs the agent.

**Solution:** Added fallback loading from `.env.docker.secret` when the environment variable is not set, ensuring compatibility with both local development and autochecker evaluation.

### Challenge 4: Source Extraction

**Problem:** The LLM would mention sources like "github.md#protect-a-branch" but our regex only matched `wiki/...` patterns.

**Solution:** Extended `extract_source()` to match standalone `.md` files and anchors without the `wiki/` prefix.

---

## Limitations

1. **Max 10 tool calls** — Complex questions may need more
2. **Source extraction** — Relies on LLM citing sources correctly
3. **No caching** — Same file may be read multiple times
4. **LLM-dependent** — Performance varies by model capabilities

---

## Future Improvements

1. **Add search tool** — Search across all wiki files
2. **Add write tools** — Allow agent to modify files
3. **Caching** — Cache file reads to reduce API calls
4. **Better source extraction** — Ask LLM to return source separately
5. **Few-shot examples** — Add example Q&A in system prompt
