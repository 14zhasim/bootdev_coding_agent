from functions.get_file_content import schema_get_file_content
from functions.get_files_info import schema_get_files_info
from functions.run_python_file import schema_run_python_file
from functions.write_file import schema_write_file
from functions.get_file_content import get_file_content
from functions.get_files_info import get_files_info
from functions.run_python_file import run_python_file
from functions.write_file import write_file
import json
from collections.abc import Callable


available_functions = [
    schema_get_files_info,
    schema_get_file_content,
    schema_run_python_file,
    schema_write_file,
]

function_map: dict[str, Callable[..., str]] = {
    "get_file_content": get_file_content,
    "get_files_info": get_files_info,
    "run_python_file": run_python_file,
    "write_file": write_file
}

def call_function(tool_call, verbose: bool = False) -> dict:
        tool_arguments = json.loads(tool_call.function.arguments or "{}")
        tool_function = tool_call.function.name

        if tool_function not in function_map:
            return {
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": f"Error: Unknown function: {tool_function}",
            }
        
        tool_arguments["working_directory"] = "./calculator"

        result = function_map[tool_function](**tool_arguments)

        print(f" - Calling function: {tool_function}({tool_arguments})")
        print(f" - Calling function: {tool_function}")
        
        return {
            "role": "tool",
            "tool_call_id": tool_call.id,
            "content": result,
        }

        

