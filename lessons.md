# OpenAI Function Calling & Structured Outputs

## Reference Docs

| Doc                            | Link                                                                                                              | Purpose                                |
| ------------------------------ | ----------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| Function calling guide         | [link](https://developers.openai.com/api/docs/guides/function-calling)                                            | Full tool structure and mental model   |
| Structured outputs guide       | [link](https://developers.openai.com/api/docs/guides/structured-outputs)                                          | Structuring LLM responses for the user |
| `completions.create` reference | [link](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create) | Request params + response object       |
| Responses API object reference | `https://platform.openai.com/docs/api-reference/responses/object`                                                 | Response shape for Responses API       |

**Key habit:** request docs and response docs are always separate pages. Read both.

## Lessons Learned

While building this project, I learned how the basic pieces of a coding agent fit together:

- Keep a conversation history array so the model has context from previous messages, tool calls, and tool results.
- Use the `os` module to work safely with file paths: joining paths, normalizing them, checking whether a target path stays inside the allowed working directory, verifying that files or directories exist, and confirming the expected file type before reading, writing, or executing anything.
- Allowing code agent to call tools:
    - Creating a single tooln(./functions):
        - SETUP:
        - Create function to run the tool - with security checks
            - Keep security checks in the local functions rather than trusting the model e.g. pwd is hardcoded in function code, not passed by LLM
            - Limit how much file content can be read and returned, which helps avoid wasting tokens and keeps responses manageable.
        - Create a JSON schema for each available tool based on its function parameters, using the OpenAI tool-calling documentation as a guide.
    - Providing multiple tools (call_function.py):
        - Store all tool schemas in a list so they can be passed to the LLM as the set of available tools.
    Calling a tool:
    - Run any generic tool (call_function.py)
        - Understand the structure the model returns when it wants to call a tool, including the tool name, JSON argument string, and tool call ID.
        - Use a function map to connect tool names from the model to the actual Python functions that should run (to check it exists).
        - Return tool output using the expected tool message format, so the model can connect the result back to the tool call it requested.

---

## 1. Two Separate APIs — Know Which One You're Using

|                         | Chat Completions API               | Responses API                  |
| ----------------------- | ---------------------------------- | ------------------------------ |
| Method                  | `client.chat.completions.create()` | `client.responses.create()`    |
| Messages param          | `messages=`                        | `input=`                       |
| Structured output param | `response_format=`                 | `text_format=`                 |
| Where output lives      | `response.choices[0].message`      | `response.output` (list)       |
| Detect function call    | `finish_reason == "tool_calls"`    | `item.type == "function_call"` |

> Boot.dev uses **Chat Completions**. The function calling guide examples use the **Responses API**. Don't mix them up.

---

## 2. Defining Tools — Full Structure

```python
tools = [
    {
        "type": "function",           # always "function" — only supported type
        "function": {
            "name": "get_files_info", # a-z, A-Z, 0-9, underscores, dashes, max 64 chars
            "description": "...",     # tells LLM when/why to call this — write this well
            "strict": True,           # optional — enforce exact schema adherence
            "parameters": {           # optional — omit entirely if function takes no args
                "type": "object",     # always "object"
                "properties": {       # your actual params go here
                    "directory": {
                        "type": "string",    # string | integer | number | boolean | array
                        "description": "...", # tells LLM what to pass
                        "enum": ["a", "b"]   # optional — restrict to allowed values only
                    }
                },
                "required": ["directory"],       # list mandatory params; omit = all optional
                "additionalProperties": False    # required when strict=True
            }
        }
    }
]
```

`parameters` follows **JSON Schema** — an external standard, not invented by OpenAI. The only keywords you need are: `type`, `properties`, `required`, `enum`, `additionalProperties`.

### Two Distinct Layers

| Layer                               | What it is                       | Fields                                                                   |
| ----------------------------------- | -------------------------------- | ------------------------------------------------------------------------ |
| OpenAI-specific (`function` object) | Describes the tool to OpenAI     | `type`, `name`, `description`, `strict`, `parameters`                    |
| JSON Schema (inside `parameters`)   | Describes the shape of arguments | `type: object`, `properties`, `required`, `enum`, `additionalProperties` |

---

## 3. Making the API Call

```python
response = client.chat.completions.create(
    model="gpt-4o",
    messages=messages,
    tools=tools,      # LLM can only call functions defined here
    n=1               # default — number of completions to return
)
```

`response.choices` is a list because of `n`. Since `n=1` by default, you always take `choices[0]`.

---

## 4. Parsing the Response — Chat Completions API

```python
message = response.choices[0].message  # grab the full message object, not just .content
                                        # because .tool_calls lives here too

if response.choices[0].finish_reason == "tool_calls":
    for tool_call in message.tool_calls:  # list — LLM can call multiple tools at once
        if tool_call.function.name == "get_files_info":

            args = json.loads(tool_call.function.arguments)  # JSON string → dict
            result = get_files_info(args["directory"])        # you execute the function

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,  # ties result back to specific call
                "content": result
            })
```

**Key points:**

- `arguments` is always a **JSON string**, never a dict — always `json.loads()` it
- `tool_calls` is a **list** — LLM can request multiple function calls at once
- `tool_call_id` ties your result back to the specific call
- Store the whole `message` object, not just `.content` — you need `.tool_calls` too
- Feed results back into `messages` and call the API again for the final response

### `json.loads()` and `json.dumps()`

```python
import json

# json.loads() — JSON string → Python dict (use when reading LLM output)
args = json.loads('{"sign": "Aquarius"}')  # → {"sign": "Aquarius"}
args["sign"]                                # → "Aquarius"

# json.dumps() — Python dict → JSON string (inverse, less common in this context)
json.dumps({"sign": "Aquarius"})           # → '{"sign": "Aquarius"}'
```

---

## 5. Structuring Outputs for the User (Not Tool Calls)

```python
# create() — you handle parsing yourself
response = client.chat.completions.create(
    model="gpt-4o",
    messages=messages,
    response_format={"type": "json_object"}
)
text = response.choices[0].message.content  # still a string → json.loads() yourself

# parse() — convenience wrapper, returns a typed Python object
response = client.beta.chat.completions.parse(
    model="gpt-4o",
    messages=messages,
    response_format=MyPydanticModel         # pass a Pydantic class
)
result = response.choices[0].message.parsed # already a MyPydanticModel instance
```

`parse()` = `create()` + `json.loads()` + Pydantic validation, all in one.

---

## 6. When to Use What

| Situation                                              | What to use                                    |
| ------------------------------------------------------ | ---------------------------------------------- |
| LLM needs to call your functions                       | `tools=`                                       |
| LLM response needs to be structured JSON for your code | `response_format` with `create()` or `parse()` |
| Agent (boot.dev)                                       | Almost always just `tools=`                    |

---

## 7. The Mental Model for Agents

```
User message
    → LLM sees tools, decides to call one
    → Returns function name + arguments (JSON string)
    → Your code executes the real function
    → You feed result back into messages
    → LLM forms final response to user
```

The LLM never executes anything directly. It only requests calls. **Your code is the bridge.**
