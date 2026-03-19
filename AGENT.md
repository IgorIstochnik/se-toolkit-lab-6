# Agent Architecture

## Overview

This agent implements an **agentic loop** that uses tools to navigate the project wiki and answer questions with proper source citations.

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

The agent has two tools for navigating the file system:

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

1. Use `list_files` to explore the wiki directory
2. Use `read_file` to read relevant files
3. Find specific sections that answer the question
4. Cite sources using `wiki/filename.md#section-anchor` format
5. Be efficient (max 10 tool calls)

---

## Tool Schemas (Function Calling)

Tool schemas are defined in OpenAI-compatible format:

```python
{
    "name": "read_file",
    "description": "Read a file from the project repository",
    "parameters": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path from project root"
            }
        },
        "required": ["path"]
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
  "answer": "To resolve a merge conflict, edit the conflicting file to choose which changes to keep, then run `git add` and `git commit`.",
  "source": "wiki/git-workflow.md#resolving-merge-conflicts",
  "tool_calls": [
    {
      "tool": "list_files",
      "args": {"path": "wiki"},
      "result": "git-workflow.md\n..."
    },
    {
      "tool": "read_file",
      "args": {"path": "wiki/git-workflow.md"},
      "result": "# Git Workflow\n\n## Resolving Merge Conflicts\n..."
    }
  ]
}
```

### Fields

- `answer` (string): The LLM's answer to the question
- `source` (string): Wiki file path with section anchor
- `tool_calls` (array): All tool calls made during the agentic loop

---

## Implementation Details

### Key Functions

| Function | Purpose |
|----------|---------|
| `is_safe_path()` | Validate path security |
| `read_file()` | Read a file from the project |
| `list_files()` | List directory contents |
| `get_tool_schemas()` | Return tool definitions for LLM |
| `execute_tool()` | Execute a tool by name |
| `call_llm_with_tools()` | Call LLM API with tool support |
| `run_agentic_loop()` | Main agentic loop logic |
| `extract_source()` | Parse source citation from answer |

### Dependencies

- `httpx`: HTTP client for LLM API requests
- `pathlib`: Safe path manipulation
- `json`: Tool argument parsing and output
- `re`: Source citation extraction

---

## Usage

```bash
# Ask a question about the wiki
uv run agent.py "How do you resolve a merge conflict?"

# Example output
{
  "answer": "...",
  "source": "wiki/git-workflow.md#resolving-merge-conflicts",
  "tool_calls": [...]
}
```

---

## Testing

Run the agent with various questions:

```bash
# Test read_file tool
uv run agent.py "How do you resolve a merge conflict?"

# Test list_files tool
uv run agent.py "What files are in the wiki directory?"

# Test multi-step reasoning
uv run agent.py "What is the difference between Docker and docker-compose?"
```

---

## Limitations

1. **Max 10 tool calls** — Complex questions may need more
2. **Source extraction** — Relies on LLM citing sources correctly
3. **No caching** — Same file may be read multiple times
4. **Wiki-only** — Tools only access the project wiki

---

## Future Improvements

1. **Add search tool** — Search across all wiki files
2. **Add write tools** — Allow agent to modify files
3. **Caching** — Cache file reads to reduce API calls
4. **Better source extraction** — Ask LLM to return source separately
