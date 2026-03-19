# Task 3 Plan: The System Agent

## Overview

This plan describes how to add the `query_api` tool to enable the agent to query the deployed backend API and answer both static system facts and data-dependent queries.

---

## 1. New Tool: `query_api`

### Purpose

Allow the agent to make HTTP requests to the deployed backend API to:

- Query database state (item counts, analytics)
- Check API behavior (status codes, error messages)
- Verify system configuration

### Tool Schema

```json
{
  "name": "query_api",
  "description": "Call the deployed backend API to query data or check system behavior",
  "parameters": {
    "type": "object",
    "properties": {
      "method": {
        "type": "string",
        "description": "HTTP method (GET, POST, PUT, DELETE)",
        "enum": ["GET", "POST", "PUT", "DELETE"]
      },
      "path": {
        "type": "string",
        "description": "API endpoint path (e.g., '/items/', '/analytics/completion-rate')"
      },
      "body": {
        "type": "string",
        "description": "Optional JSON request body for POST/PUT requests"
      }
    },
    "required": ["method", "path"]
  }
}
```

### Implementation

```python
def query_api(method: str, path: str, body: Optional[str] = None) -> str:
    """
    Call the deployed backend API.
    
    Args:
        method: HTTP method (GET, POST, etc.)
        path: API endpoint path
        body: Optional JSON request body
    
    Returns:
        JSON string with status_code and response body
    """
    # Read config from environment
    api_base = os.environ.get("AGENT_API_BASE_URL", "http://localhost:42002")
    api_key = os.environ.get("LMS_API_KEY")
    
    if not api_key:
        return "Error: LMS_API_KEY not set in environment"
    
    # Build URL
    url = f"{api_base.rstrip('/')}{path}"
    
    # Set headers
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    # Make request
    try:
        response = httpx.request(
            method=method,
            url=url,
            headers=headers,
            json=json.loads(body) if body else None
        )
        
        result = {
            "status_code": response.status_code,
            "body": response.json() if response.content else response.text
        }
        return json.dumps(result)
    
    except Exception as e:
        return f"Error: {str(e)}"
```

---

## 2. Environment Variables

### Required Variables

| Variable | Purpose | Source | Default |
|----------|---------|--------|---------|
| `LLM_API_KEY` | LLM provider authentication | `.env.agent.secret` | - |
| `LLM_API_BASE` | LLM API endpoint | `.env.agent.secret` | - |
| `LLM_MODEL` | Model name | `.env.agent.secret` | - |
| `LMS_API_KEY` | Backend API authentication | `.env.docker.secret` | - |
| `AGENT_API_BASE_URL` | Backend API base URL | Environment or `.env` | `http://localhost:42002` |

### Loading Strategy

```python
def get_llm_config() -> dict[str, str]:
    """Load LLM configuration from environment variables."""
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
        print_debug(f"Error: Missing required environment variables: {', '.join(missing)}")
        sys.exit(1)
    
    return config
```

---

## 3. System Prompt Updates

The system prompt should guide the LLM to choose the right tool:

```
You are a documentation and system assistant with access to three tools:
- list_files: List files in a directory
- read_file: Read the contents of a file
- query_api: Call the deployed backend API

To answer questions:
1. For wiki documentation questions → use list_files and read_file
2. For system facts (framework, ports, status codes) → use read_file on source code
3. For data queries (item counts, scores, analytics) → use query_api
4. For API behavior questions → use query_api to test endpoints

Always cite sources for wiki/code questions using: path/to/file.md#section
For API queries, include the endpoint path in your answer.

Maximum 10 tool calls per question. Be efficient in your tool usage.
```

---

## 4. Benchmark Questions Analysis

| # | Question | Tool(s) | Expected Answer |
|---|----------|---------|-----------------|
| 0 | Protect a branch (wiki) | read_file | branch, protect |
| 1 | SSH connection (wiki) | read_file | ssh, key, connect |
| 2 | Python web framework | read_file | FastAPI |
| 3 | API router modules | list_files | items, interactions, analytics, pipeline |
| 4 | Items in database | query_api | number > 0 |
| 5 | Status code without auth | query_api | 401 or 403 |
| 6 | /analytics/completion-rate error | query_api, read_file | ZeroDivisionError |
| 7 | /analytics/top-learners error | query_api, read_file | TypeError, None |
| 8 | Request lifecycle (LLM judge) | read_file | Caddy → FastAPI → auth → ORM → PostgreSQL |
| 9 | ETL idempotency (LLM judge) | read_file | external_id check, duplicates skipped |

---

## 5. Implementation Steps

1. **Add `query_api` tool function**
   - Read `LMS_API_KEY` and `AGENT_API_BASE_URL` from environment
   - Implement HTTP client with authentication
   - Handle errors gracefully

2. **Update tool schemas**
   - Add `query_api` to `get_tool_schemas()`
   - Update `execute_tool()` to handle `query_api`

3. **Update system prompt**
   - Guide LLM on when to use each tool
   - Clarify source citation for different question types

4. **Test locally**
   - Run `uv run run_eval.py`
   - Fix failures iteratively
   - Document lessons learned

5. **Add regression tests**
   - Test `query_api` for database queries
   - Test `read_file` for source code questions

---

## 6. Expected Challenges

| Challenge | Mitigation |
|-----------|------------|
| LLM uses wrong tool for question type | Improve system prompt with clear guidelines |
| API authentication fails | Verify LMS_API_KEY is loaded correctly |
| Agent doesn't explain API errors | Prompt LLM to read source code after API error |
| LLM judge questions need more reasoning | Enhance system prompt for multi-step analysis |
| Environment variables not loaded | Add fallback loading from multiple .env files |

---

## 7. Testing Strategy

### Local Testing

```bash
# Run full benchmark
uv run run_eval.py

# Run specific question for debugging
uv run run_eval.py --index 4
```

### Manual Testing

```bash
# Test query_api tool
uv run agent.py "How many items are in the database?"

# Test source code reading
uv run agent.py "What Python web framework does the backend use?"

# Test multi-step reasoning
uv run agent.py "Query /analytics/completion-rate for lab-99 and explain the error"
```

---

## 8. Success Criteria

- [ ] `query_api` tool implemented and authenticated
- [ ] All 10 benchmark questions pass
- [ ] Agent uses correct tools for each question type
- [ ] Environment variables loaded from correct sources
- [ ] 2 new regression tests added and passing
- [ ] AGENT.md updated with lessons learned (200+ words)

---

## 9. Initial Benchmark Run Plan

1. Implement `query_api` tool ✅
2. Run `uv run run_eval.py` to get baseline score ✅
3. Document first failures in this plan ✅
4. Iterate on:
   - Tool descriptions ✅ Improved query_api description
   - System prompt ✅ Added explicit path guidance and "complete research first" instruction
   - Error handling ✅ Added fallback for LMS_API_KEY
5. Re-run until all 10 questions pass ⏳ In progress

## 10. Benchmark Progress

### Run 1

- **Score:** 2/10 (20%)
- **Passed:**
  - Q1: Protect a branch (wiki) ✅
  - Q2: SSH connection (wiki) ✅
- **Failed:**
  - Q3: Python web framework - LLM exploring but not reading source code
  - Q4-Q10: Not yet tested

### Issues Identified

1. LLM stops exploring before reading the actual file
2. Path confusion (ssh.md vs wiki/ssh.md)
3. LLM provides conversational answers before completing research

### Next Iterations Needed

1. Improve system prompt to be more directive about reading files
2. Consider adding examples in the system prompt
3. Test each failing question individually to understand the pattern
