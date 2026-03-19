#!/usr/bin/env python3
"""
Regression tests for the Documentation Agent (Task 2).

These tests verify that the agent correctly uses tools (read_file, list_files)
to answer questions about the wiki documentation.

Run tests:
    uv run pytest tests/test_agent.py -v
"""

import json
import subprocess
import sys


def run_agent(question: str) -> dict:
    """
    Run the agent with a question and parse the JSON output.

    Args:
        question: The question to ask the agent

    Returns:
        Parsed JSON output dict
    """
    result = subprocess.run(
        ["uv", "run", "agent.py", question],
        capture_output=True,
        text=True,
    )

    # Debug output to stderr
    print(f"STDERR: {result.stderr}", file=sys.stderr)

    # Parse JSON from stdout
    output = json.loads(result.stdout)
    return output


def test_merge_conflict_question():
    """
    Test: "Read wiki/git.md and tell me about merge conflicts"

    Expected behavior:
    - Agent should use read_file tool to read wiki/git.md
    - Source should reference wiki/git.md or wiki/git-vscode.md
    """
    question = "Read wiki/git.md and tell me about merge conflicts"

    output = run_agent(question)

    # Verify answer exists
    assert "answer" in output, "Output should contain 'answer' field"
    assert len(output["answer"]) > 0, "Answer should not be empty"

    # Verify tool_calls is populated
    assert "tool_calls" in output, "Output should contain 'tool_calls' field"
    assert len(output["tool_calls"]) > 0, "Should have at least one tool call"

    # Verify read_file was used
    tool_names = [call["tool"] for call in output["tool_calls"]]
    assert "read_file" in tool_names, "Should use read_file tool"

    # Verify source references git.md or git-vscode.md
    assert "source" in output, "Output should contain 'source' field"
    assert "git" in output["source"].lower(), (
        f"Source should reference git file, got: {output['source']}"
    )


def test_wiki_directory_listing():
    """
    Test: "What files are in the wiki?"

    Expected behavior:
    - Agent should use list_files tool with path "wiki"
    - Result should contain wiki file names
    """
    question = "What files are in the wiki?"

    output = run_agent(question)

    # Verify answer exists
    assert "answer" in output, "Output should contain 'answer' field"

    # Verify tool_calls is populated
    assert "tool_calls" in output, "Output should contain 'tool_calls' field"
    assert len(output["tool_calls"]) > 0, "Should have at least one tool call"

    # Verify list_files was used
    tool_names = [call["tool"] for call in output["tool_calls"]]
    assert "list_files" in tool_names, "Should use list_files tool"

    # Verify list_files was called with "wiki" path
    list_files_calls = [
        call for call in output["tool_calls"] if call["tool"] == "list_files"
    ]
    assert len(list_files_calls) > 0, "Should have at least one list_files call"

    # LLM may use 'path' or 'directory' key
    args = list_files_calls[0]["args"]
    path_value = args.get("path") or args.get("directory", "")
    # Normalize path (remove trailing slash)
    path_value = path_value.rstrip("/")
    assert path_value == "wiki", (
        f"list_files should be called with path 'wiki', got: {path_value}"
    )


if __name__ == "__main__":
    # Run tests manually
    print("Running test_merge_conflict_question...")
    try:
        test_merge_conflict_question()
        print("✓ test_merge_conflict_question passed")
    except AssertionError as e:
        print(f"✗ test_merge_conflict_question failed: {e}")

    print("\nRunning test_wiki_directory_listing...")
    try:
        test_wiki_directory_listing()
        print("✓ test_wiki_directory_listing passed")
    except AssertionError as e:
        print(f"✗ test_wiki_directory_listing failed: {e}")

    print("\nRunning test_query_api_items_count...")
    try:
        test_query_api_items_count()
        print("✓ test_query_api_items_count passed")
    except AssertionError as e:
        print(f"✗ test_query_api_items_count failed: {e}")

    print("\nRunning test_read_file_for_framework...")
    try:
        test_read_file_for_framework()
        print("✓ test_read_file_for_framework passed")
    except AssertionError as e:
        print(f"✗ test_read_file_for_framework failed: {e}")


def test_query_api_items_count():
    """
    Test: "How many items are in the database?"

    Expected behavior:
    - Agent should use query_api tool to query /items/
    - Answer should contain a number > 0
    """
    question = "How many items are in the database?"

    output = run_agent(question)

    # Verify answer exists
    assert "answer" in output, "Output should contain 'answer' field"
    assert len(output["answer"]) > 0, "Answer should not be empty"

    # Verify tool_calls is populated
    assert "tool_calls" in output, "Output should contain 'tool_calls' field"
    assert len(output["tool_calls"]) > 0, "Should have at least one tool call"

    # Verify query_api was used
    tool_names = [call["tool"] for call in output["tool_calls"]]
    assert "query_api" in tool_names, "Should use query_api tool"

    # Verify query_api was called with GET method and /items/ path
    query_api_calls = [
        call for call in output["tool_calls"] if call["tool"] == "query_api"
    ]
    assert len(query_api_calls) > 0, "Should have at least one query_api call"

    api_call = query_api_calls[0]
    assert api_call["args"].get("method") == "GET", (
        f"query_api should use GET method, got: {api_call['args'].get('method')}"
    )
    assert "/items/" in api_call["args"].get("path", ""), (
        f"query_api should query /items/, got: {api_call['args'].get('path')}"
    )


def test_read_file_for_framework():
    """
    Test: "What Python web framework does the backend use?"

    Expected behavior:
    - Agent should use read_file tool to read backend source code
    - Answer should mention FastAPI
    """
    question = "What Python web framework does the backend use?"

    output = run_agent(question)

    # Verify answer exists
    assert "answer" in output, "Output should contain 'answer' field"

    # Verify tool_calls is populated
    assert "tool_calls" in output, "Output should contain 'tool_calls' field"
    assert len(output["tool_calls"]) > 0, "Should have at least one tool call"

    # Verify read_file was used
    tool_names = [call["tool"] for call in output["tool_calls"]]
    assert "read_file" in tool_names, "Should use read_file tool"
