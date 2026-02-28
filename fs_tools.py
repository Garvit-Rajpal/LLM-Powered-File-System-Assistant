from datetime import datetime
from pathlib import Path
import re
from typing import Any, Optional


def _file_metadata(path: Path) -> dict[str, Any]:
    stat = path.stat()
    return {
        "name": path.name,
        "path": str(path.resolve()),
        "extension": path.suffix.lower(),
        "size_bytes": stat.st_size,
        "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
    }


def _read_txt(path: Path) -> str:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(errors="ignore")


def _read_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ImportError("pypdf is required to read PDF files") from exc

    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()


def _read_docx(path: Path) -> str:
    try:
        from docx import Document
    except ImportError as exc:
        raise ImportError("python-docx is required to read DOCX files") from exc

    document = Document(str(path))
    return "\n".join(p.text for p in document.paragraphs if p.text).strip()


def read_file(filepath: str) -> dict[str, Any]:
    path = Path(filepath)
    response: dict[str, Any] = {
        "success": False,
        "filepath": str(path),
        "metadata": None,
        "content": "",
        "error": None,
    }

    try:
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"File not found: {filepath}")

        extension = path.suffix.lower()
        if extension == ".txt":
            content = _read_txt(path)
        elif extension == ".pdf":
            content = _read_pdf(path)
        elif extension == ".docx":
            content = _read_docx(path)
        else:
            raise ValueError(
                f"Unsupported file type '{extension}'. Supported types: .txt, .pdf, .docx"
            )

        response["success"] = True
        response["content"] = content
        response["metadata"] = _file_metadata(path)
        return response

    except Exception as exc:
        response["error"] = str(exc)
        return response


def list_files(directory: str, extension: Optional[str] = None) -> list[dict[str, Any]]:
    dir_path = Path(directory)
    if not dir_path.exists() or not dir_path.is_dir():
        return []

    normalized_extension = None
    if extension:
        normalized_extension = extension.lower()
        if not normalized_extension.startswith("."):
            normalized_extension = f".{normalized_extension}"

    files: list[dict[str, Any]] = []
    for path in sorted(dir_path.rglob("*")):
        if not path.is_file():
            continue

        if normalized_extension and path.suffix.lower() != normalized_extension:
            continue

        files.append(_file_metadata(path))

    return files


def write_file(filepath: str, content: str) -> dict[str, Any]:
    path = Path(filepath)
    response: dict[str, Any] = {
        "success": False,
        "filepath": str(path),
        "bytes_written": 0,
        "error": None,
    }

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        response["success"] = True
        response["bytes_written"] = len(content.encode("utf-8"))
        return response
    except Exception as exc:
        response["error"] = str(exc)
        return response


def search_in_file(filepath: str, keyword: str) -> dict[str, Any]:
    response: dict[str, Any] = {
        "success": False,
        "filepath": filepath,
        "keyword": keyword,
        "total_matches": 0,
        "matches": [],
        "error": None,
    }

    if not keyword:
        response["error"] = "Keyword must not be empty"
        return response

    file_result = read_file(filepath)
    if not file_result.get("success"):
        response["error"] = file_result.get("error") or "Could not read file"
        return response

    text = file_result.get("content", "")
    pattern = re.compile(re.escape(keyword), re.IGNORECASE)
    context_window = 50

    matches: list[dict[str, Any]] = []
    for match in pattern.finditer(text):
        start = match.start()
        end = match.end()
        left = max(0, start - context_window)
        right = min(len(text), end + context_window)
        context = text[left:right].replace("\n", " ").strip()

        matches.append(
            {
                "match": match.group(0),
                "start": start,
                "end": end,
                "context": context,
            }
        )

    response["success"] = True
    response["matches"] = matches
    response["total_matches"] = len(matches)
    return response
