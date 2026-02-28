from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

import google.generativeai as genai

from fs_tools import list_files, read_file, search_in_file, write_file


SYSTEM_PROMPT = """
You are a file-system assistant for resume analysis.
When needed, call tools to inspect files, search resumes, and write output files.
Prefer tool calls over guessing.
Always provide concise, actionable answers.
If a user asks about resumes and does not provide a directory, use sample_data/resumes as the default directory.
""".strip()

DEFAULT_RESUMES_DIR = "sample_data/resumes"
DEFAULT_MODEL = "gemini-2.5-flash-lite"


FUNCTION_MAP: dict[str, Callable[..., dict[str, Any] | list[dict[str, Any]]]] = {
    "read_file": read_file,
    "list_files": list_files,
    "write_file": write_file,
    "search_in_file": search_in_file,
}


def _load_dotenv_if_present() -> None:
    dotenv_path = Path(".env")
    if not dotenv_path.exists() or not dotenv_path.is_file():
        return

    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _build_tool_declarations() -> list[Any]:
    schema_type = genai.protos.Type

    read_file_decl = genai.protos.FunctionDeclaration(
        name="read_file",
        description="Read a resume file (.txt, .pdf, .docx) and return content with metadata.",
        parameters=genai.protos.Schema(
            type=schema_type.OBJECT,
            properties={
                "filepath": genai.protos.Schema(
                    type=schema_type.STRING,
                    description="Path to the file to read",
                )
            },
            required=["filepath"],
        ),
    )

    list_files_decl = genai.protos.FunctionDeclaration(
        name="list_files",
        description="List files in a directory, optionally filtered by extension.",
        parameters=genai.protos.Schema(
            type=schema_type.OBJECT,
            properties={
                "directory": genai.protos.Schema(
                    type=schema_type.STRING,
                    description="Directory path to scan",
                ),
                "extension": genai.protos.Schema(
                    type=schema_type.STRING,
                    description="Optional extension filter like .txt or .pdf",
                ),
            },
            required=["directory"],
        ),
    )

    write_file_decl = genai.protos.FunctionDeclaration(
        name="write_file",
        description="Write content to a file and create parent directories if needed.",
        parameters=genai.protos.Schema(
            type=schema_type.OBJECT,
            properties={
                "filepath": genai.protos.Schema(
                    type=schema_type.STRING,
                    description="Target file path",
                ),
                "content": genai.protos.Schema(
                    type=schema_type.STRING,
                    description="Content to write",
                ),
            },
            required=["filepath", "content"],
        ),
    )

    search_in_file_decl = genai.protos.FunctionDeclaration(
        name="search_in_file",
        description="Case-insensitive keyword search in a file and return contextual matches.",
        parameters=genai.protos.Schema(
            type=schema_type.OBJECT,
            properties={
                "filepath": genai.protos.Schema(
                    type=schema_type.STRING,
                    description="File path to search in",
                ),
                "keyword": genai.protos.Schema(
                    type=schema_type.STRING,
                    description="Keyword to search for",
                ),
            },
            required=["filepath", "keyword"],
        ),
    )

    tool = genai.protos.Tool(
        function_declarations=[
            read_file_decl,
            list_files_decl,
            write_file_decl,
            search_in_file_decl,
        ]
    )
    return [tool]


def _create_chat(model_name: str | None = None):
    _load_dotenv_if_present()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is not set. Add it to .env or export it before running this assistant."
        )

    resolved_model = model_name or os.getenv("GEMINI_MODEL") or DEFAULT_MODEL

    genai.configure(api_key=api_key)

    model = genai.GenerativeModel(
        model_name=resolved_model,
        system_instruction=SYSTEM_PROMPT,
        tools=_build_tool_declarations(),
    )
    return model.start_chat()


def _extract_text_from_response(response: Any) -> str:
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return ""

    parts = getattr(candidates[0].content, "parts", [])
    text_segments: list[str] = []
    for part in parts:
        text_value = getattr(part, "text", None)
        if text_value:
            text_segments.append(text_value)

    return "\n".join(text_segments).strip()


def _send_with_function_calling(chat: Any, user_message: str) -> str:
    normalized_message = user_message
    lowered = user_message.lower()
    if (
        "resume" in lowered
        and DEFAULT_RESUMES_DIR not in user_message
        and "folder" not in lowered
        and "directory" not in lowered
    ):
        normalized_message = (
            f"{user_message}\n"
            f"If no directory is specified, use {DEFAULT_RESUMES_DIR}."
        )

    response = chat.send_message(normalized_message)

    for _ in range(6):
        candidates = getattr(response, "candidates", None)
        if not candidates:
            break

        parts = candidates[0].content.parts
        function_calls = [
            part.function_call
            for part in parts
            if getattr(part, "function_call", None)
            and getattr(part.function_call, "name", None)
        ]

        if not function_calls:
            break

        function_responses = []
        for function_call in function_calls:
            function_name = function_call.name
            function_to_call = FUNCTION_MAP.get(function_name)

            if not function_to_call:
                result: dict[str, Any] = {
                    "success": False,
                    "error": f"Unknown function: {function_name}",
                }
            else:
                arguments = dict(function_call.args)
                result = function_to_call(**arguments)

            function_responses.append(
                genai.protos.Part(
                    function_response=genai.protos.FunctionResponse(
                        name=function_name,
                        response={"result": result},
                    )
                )
            )

        response = chat.send_message(function_responses)

    return _extract_text_from_response(response)


def ask_assistant(query: str, model_name: str | None = None) -> str:
    chat = _create_chat(model_name=model_name)
    return _send_with_function_calling(chat, query)


def run_cli() -> None:
    print("Gemini File Assistant")
    print("Type 'exit' to quit.\n")

    chat = _create_chat()

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in {"exit", "quit"}:
            print("Assistant: Bye!")
            break

        if not user_input:
            continue

        try:
            output = _send_with_function_calling(chat, user_input)
            print(f"Assistant: {output}\n")
        except Exception as exc:
            print(f"Assistant: Error: {exc}\n")


if __name__ == "__main__":
    resumes_dir = Path("sample_data/resumes")
    if resumes_dir.exists():
        print(f"Using sample data directory: {resumes_dir.resolve()}")
    run_cli()
