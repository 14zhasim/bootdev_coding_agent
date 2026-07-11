# Bootdev Agent

Note to self: lessons.md has personal learnings as a reference

A small CLI coding agent that uses an OpenAI-compatible chat completions API to decide which local function to call, executes that function, and returns the result as a tool message.

The `calculator/` directory is intentionally treated as example code for the agent to inspect, edit, and run. It is not the main project. The main codebase is the agent around it: `main.py`, `call_function.py`, `prompts.py`, and the tool implementations in `functions/`.

## What This Project Does

This project demonstrates the basic loop behind a coding agent:

1. Take a user prompt from the command line.
2. Send the prompt, system instructions, and available tool schemas to the model.
3. Let the model choose whether to call a tool.
4. Dispatch the requested tool call to a real local Python function.
5. Package the function result as a tool message.
6. Append that tool message to the conversation.
7. Repeat until the model returns a final text response.

The agent can currently:

- List files and directories.
- Read file contents.
- Run Python files.
- Write or overwrite files.

All of these actions are scoped to the `./calculator` working directory.

### Run demo:
Line 15 of calculator/pkg/calculator.py has a bug - should have precedence of 1, not 3

You can give the agent a single prompt to fix this, and it will handle the entire process on its own.

```bash
uv run main.py "fix the bug: 3 + 7 * 2 shouldn't be 20"
```

This is by:
1. reading get_files_info and get_file_content to understand the ./calculator directory and find the bug in the relevant files
2. Call write_file to update the file with the bug fixed
3. Call run_python_file to run code and confirm the fix
4. End with a message from llm explaining what it had done

## Codebase Flow

```mermaid
flowchart TD
    A[CLI User] -->|python main.py prompt --verbose?| B[main.py]

    B --> C[Load .env]
    C --> D[Read OPENROUTER_API_KEY]
    D --> E[Create OpenAI client using OpenRouter base_url]

    B --> F[Parse CLI args]
    F --> G[Build messages list]

    G --> G1[system prompt from prompts.py]
    G --> G2[user prompt from CLI]

    B --> H[Send chat.completions.create request]

    H --> I[OpenRouter / OpenAI-compatible API]
    I --> J[Model response]

    J --> K{Did model request tool calls?}

    K -->|No| L[Print final assistant response]
    L --> M[Exit successfully]

    K -->|Yes| N[For each tool_call]
    N --> O[call_function.py: call_function]

    O --> P[Read tool_call.function.name]
    O --> Q[Parse tool_call.function.arguments JSON string into dict]
    O --> R[Look up function_name in function_map]

    R -->|Unknown function| S[Return tool message with error content]

    R -->|Known function| T[Inject working_directory = ./calculator]
    T --> U[Call selected local Python function with **function_args]

    U --> V{Which function?}

    V --> V1[get_files_info]
    V --> V2[get_file_content]
    V --> V3[run_python_file]
    V --> V4[write_file]

    V1 --> W[Read/list files under ./calculator]
    V2 --> X[Read file content under ./calculator]
    V3 --> Y[Execute Python file under ./calculator]
    V4 --> Z[Write file under ./calculator]

    W --> AA[Return string result]
    X --> AA
    Y --> AA
    Z --> AA

    AA --> AB[Wrap result as tool message dict]
    S --> AB

    AB --> AC[Append tool message to messages]
    AC --> H

    H --> AD[Model sees tool result and decides next step]
```

## Key Files

### `main.py`

The CLI entry point.

Responsibilities:

- Loads environment variables.
- Creates the OpenAI-compatible client.
- Parses the user prompt and `--verbose` flag.
- Builds the initial `messages` list.
- Sends requests to the model.
- Handles model responses.
- Calls local tools when the model requests them.
- Appends tool results back into the conversation.

The main loop runs for up to 20 model/tool-call cycles. If the model returns a normal assistant message instead of a tool call, the program prints that response and exits.

### `prompts.py`

Contains the system prompt that tells the model what kind of agent it is and what operations it can perform.

The prompt also tells the model that it should use paths relative to its working directory and that it does not need to provide the actual `working_directory` argument itself.

### `call_function.py`

The dispatcher between model-requested tool calls and real Python functions.

It contains:

- `available_functions`: the list of tool schemas sent to the model.
- `function_map`: a mapping from function names to callable Python functions.
- `call_function(...)`: the function that parses a tool call, executes the matching local function, and returns a tool message dictionary.

The important translation here is:

```python
function_name = tool_call.function.name
function_args = json.loads(tool_call.function.arguments or "{}")
function_args["working_directory"] = "./calculator"
result = function_map[function_name](**function_args)
```

The return value is shaped like this because OpenAI-compatible chat APIs expect tool results to come back as tool messages:

```python
{
    "role": "tool",
    "tool_call_id": tool_call.id,
    "content": result,
}
```

### `functions/`

Contains the actual local tool implementations and their schemas.

Each module generally has two parts:

1. A schema dictionary describing the tool to the model.
2. A Python function that performs the real local action.

Current tools:

- `get_files_info.py`: lists files and directories.
- `get_file_content.py`: reads a file.
- `run_python_file.py`: runs a Python file.
- `write_file.py`: writes content to a file.

### `test_*.py`

Unit tests for the local tool functions.

These tests focus on whether the individual file tools behave correctly, especially around path handling and error cases.

## Running The Agent

Create a `.env` file with your API key:

```bash
OPENROUTER_API_KEY=your_api_key_here
```

Run the agent with a prompt:

```bash
python main.py "list the files in the current directory"
```

Use verbose mode to see the tool calls and results:

```bash
python main.py "run the calculator tests" --verbose
```

Example prompts:

```bash
python main.py "list the contents of the pkg directory" --verbose
python main.py "show me the contents of pkg/calculator.py" --verbose
python main.py "run tests.py" --verbose
python main.py "write hello world to notes.txt" --verbose
```

## Tool Calling Model

The model does not directly run code. It only asks for a tool call by returning a structured object like:

```text
tool_call.function.name
tool_call.function.arguments
tool_call.id
```

The agent then:

1. Reads the requested function name.
2. Parses the JSON arguments into a Python dictionary.
3. Looks up the matching local function.
4. Adds the hidden `working_directory`.
5. Calls the function.
6. Returns the result as a tool message.

This is the key distinction:

- Dot access, like `tool_call.function.name`, is used for SDK objects.
- Dictionary access, like `function_args["working_directory"]`, is used for normal Python dictionaries.
- The returned tool message is also a dictionary because it must match the API's expected message format.

## Safety Boundary

The agent injects this argument before calling any local function:

```python
function_args["working_directory"] = "./calculator"
```

That means the model does not get to choose the root directory. Each file tool also checks that the target path stays inside the permitted working directory before reading, writing, listing, or executing anything.

For example, a request to read `../main.py` should be rejected because it escapes the sandbox.

## Project Structure

```text
.
├── main.py
├── call_function.py
├── prompts.py
├── functions/
│   ├── get_file_content.py
│   ├── get_files_info.py
│   ├── run_python_file.py
│   └── write_file.py
├── test_get_file_content.py
├── test_get_files_info.py
├── test_run_python_file.py
├── test_write_file.py
└── calculator/
    └── example project used as the agent sandbox
```

## Development Notes

The `test_*.py` files are small script-style checks for the local tools. Run them directly, for example:

```bash
python test_get_files_info.py
python test_get_file_content.py
python test_run_python_file.py
python test_write_file.py
```

The `calculator/` folder is useful for testing realistic agent behavior because the model can inspect files, run tests, and write fixes without needing access to the rest of this repository.
