# LLM-Powered File System Assistant (Gemini)

This project implements a file-system toolkit and an LLM assistant that uses **Gemini API tool calling** to work with resume files.

## Features

### Part A: Core File System Tools (`fs_tools.py`)
- `read_file(filepath: str) -> dict`
  - Supports `.txt`, `.pdf`, `.docx`
  - Extracts content + metadata
  - Returns graceful error responses
- `list_files(directory: str, extension: str | None = None) -> list`
  - Lists files recursively
  - Optional extension filter
  - Includes metadata (name, size, modified date)
- `write_file(filepath: str, content: str) -> dict`
  - Creates missing directories
  - Writes UTF-8 text
  - Returns success/failure payload
- `search_in_file(filepath: str, keyword: str) -> dict`
  - Case-insensitive keyword search
  - Returns matches with surrounding context

### Part B: LLM Integration (`llm_file_assistant.py`)
- Uses Gemini (`google-generativeai`) with **automatic function calling**
- Exposes all file tools to the LLM
- Supports interactive CLI chat

## Project Structure

```text
.
├── fs_tools.py
├── llm_file_assistant.py
├── requirements.txt
├── sample_data/
│   └── resumes/
│       ├── resume_john_doe.txt
│       ├── resume_jane_smith.txt
│       ├── resume_michael_lee.txt
│       ├── resume_emily_clark.txt
│       ├── resume_raj_patel.txt
│       └── resume_sophia_nguyen.txt
└── README.md
```

## Setup

1. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Set your Gemini API key:

```bash
export GEMINI_API_KEY="your_api_key_here"
```

## Usage

Run the assistant:

```bash
python llm_file_assistant.py
```

Example prompts:
- `Read all resumes in the sample_data/resumes folder`
- `Find resumes mentioning Python experience`
- `Create a summary file for sample_data/resumes/resume_john_doe.txt`

## Notes
- `read_file` supports PDF and DOCX if valid files are provided.
- Dummy resume files are included in `sample_data/resumes` for quick demo.

## Deliverables Checklist
- [x] Source code with documentation
- [x] `requirements.txt`
- [x] 5-10 dummy resume files (6 included)
- [x] `README.md` setup and usage
- [ ] Demo video (2-3 min) — record and attach separately
