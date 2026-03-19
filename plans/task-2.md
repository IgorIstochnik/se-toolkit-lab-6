# Task 2 Plan: The Documentation Agent

## Overview

This plan describes how to implement an agentic loop that allows the LLM to use tools (`read_file`, `list_files`) to navigate the project wiki and answer questions with proper source citations.

---

## 1. Tool Definitions

### 1.1 `read_file` Tool

**Purpose:** Read the contents of a file from the project repository.

**Parameters:**
- `path` (string, required): Relative path from project root (e.g., `wiki/git-workflow.md`)

**Returns:** 
- File contents as a string on success
- Error message if file doesn't exist or path is invalid

**Security:**
- Reject paths containing `../` (directory traversal)
- Reject absolute paths (must be relative)
- Only allow files within the project directory

**Schema (OpenAI function-calling format):**
```json
{
  "name": "read_file",
  "description": "Read a file from the project repository",
  "parameters": {
    "type": "object",
    "properties": {
      "path": {
        "type": "string",
        "description": "Relative path from project root (e.g., 'wiki/git.md')"
      }
    },
    "required": ["path"]
  }
}
```

### 1.2 `list_files` Tool

**Purpose:** List files and directories at a given path.

**Parameters:**
- `path` (string, required): Relative directory path from project root

**Returns:** 
- Newline-separated list of file/directory names
- Error message if directory doesn't exist or path is invalid

**Security:**
- Same path validation as `read_file`
- Only allow directories within the project directory

**Schema:**
```json
{
  "name": "list_files",
  "description": "List files and directories in a directory",
  "parameters": {
    "type": "object",
    "properties": {
      "path": {
        "type": "string",
        "description": "Relative directory path from project root (e.g., 'wiki')"
      }
    },
    "required": ["path"]
  }
}
```

---

## 2. Agentic Loop Implementation

### 2.1 Loop Structure

```
1. Send user question + tool schemas to LLM
2. Parse LLM response:
   - If tool_calls present:
     a. Execute each tool
     b. Collect results
     c. Send results back to LLM as 'tool' role messages
     d. Repeat from step 2 (max 10 iterations)
   - If no tool_calls (text response):
     a. Extract answer and source
     b. Return JSON output
3. Exit
```

### 2.2 Message Format

**Initial request:**
```python
messages = [
    {"role": "system", "content": SYSTEM_PROMPT},
    {"role": "user", "content": question}
]
```

**After tool execution:**
```python
messages.append({
    "role": "assistant",
    "content": None,
    "tool_calls": [...]  # from LLM response
})
for tool_result in results:
    messages.append({
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": tool_result
    })
```

### 2.3 System Prompt Strategy

The system prompt should:
1. Explain the available tools
2. Instruct the LLM to use `list_files` to discover wiki files
3. Instruct the LLM to use `read_file` to find answers
4. Require the LLM to cite sources (file path + section anchor)
5. Limit to 10 tool calls maximum

Example:
```
You are a documentation assistant. You have access to two tools:
- list_files: List files in a directory
- read_file: Read the contents of a file

To answer questions:
1. Use list_files to explore the wiki directory structure
2. Use read_file to read relevant documentation files
3. Find the specific section that answers the question
4. Provide the answer with a source citation (file path + section anchor)

Always cite your sources using the format: wiki/filename.md#section-anchor
```

---

## 3. Path Security

### 3.1 Validation Rules

```python
def is_safe_path(path: str) -> bool:
    # Reject absolute paths
    if path.startswith('/'):
        return False
    # Reject directory traversal
    if '..' in path or path.startswith('/'):
        return False
    # Normalize and verify within project root
    resolved = (PROJECT_ROOT / path).resolve()
    return str(resolved).startswith(str(PROJECT_ROOT))
```

### 3.2 Error Handling

- Return clear error messages for invalid paths
- Do not raise exceptions that leak filesystem details
- Log errors to stderr for debugging

---

## 4. Output Format

```json
{
  "answer": "The answer text from the LLM",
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
      "result": "..."
    }
  ]
}
```

---

## 5. Implementation Steps

1. **Add tool schemas** - Define JSON schemas for `read_file` and `list_files`
2. **Implement tool functions** - Python functions that execute the tools
3. **Update LLM call** - Add `tools` parameter to API request
4. **Parse tool calls** - Extract `tool_calls` from LLM response
5. **Execute tools** - Run tool functions with provided arguments
6. **Build conversation** - Append tool results as `tool` role messages
7. **Loop** - Repeat until LLM returns final answer (max 10 iterations)
8. **Extract source** - Parse source citation from LLM's final response
9. **Output JSON** - Return answer, source, and tool_calls

---

## 6. Testing Strategy

### Test 1: Merge Conflict Question
**Input:** `"How do you resolve a merge conflict?"`
**Expected:**
- `read_file` in tool_calls
- `wiki/git-workflow.md` in source or tool results

### Test 2: Wiki Exploration Question
**Input:** `"What files are in the wiki?"`
**Expected:**
- `list_files` in tool_calls
- `wiki` directory listing in results

---

## 7. Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| LLM calls too many tools | Enforce 10-call limit in loop |
| Path traversal attack | Validate all paths before access |
| LLM doesn't cite sources | System prompt emphasis + post-processing |
| Infinite loop | Max iterations + proper message building |

---

## 8. Files to Modify

- `agent.py` - Main implementation (tools, loop, output)
- `AGENT.md` - Document tools and agentic architecture
- `tests/test_agent.py` - Add 2 regression tests
