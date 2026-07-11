import os
import subprocess

schema_run_python_file = {
    "type": "function",
    "function": {
        "name": "run_python_file",
        "description": "Run/execute a given .py file",
        "parameters": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Directory path to the file whose contents will be returned, that you should provide, with the file path being relative to the working directory (default is the working directory itself)",
                },
                "args": {
                    "type": "array",
                    "description": "execute a .py file alongisde any other subsequent command line arguments",
                    "items": {
                        "type": "string",
                        "description": "command line arguments, that you can provide"
                    }
                }
            }
        }

    }
}



def run_python_file(
    working_directory: str, file_path: str, args: list[str] | None = None
) -> str:
    try:
        working_dir_abs = os.path.abspath(working_directory)
        target_dir = os.path.normpath(os.path.join(working_dir_abs, file_path))
        valid_target_dir = os.path.commonpath([working_dir_abs, target_dir]) 

        if valid_target_dir != working_dir_abs:
            return f'Error: Cannot execute "{file_path}" as it is outside the permitted working directory'
        
        if not os.path.isfile(target_dir):
            return f'Error: "{file_path}" does not exist or is not a regular file'     

        if not target_dir.endswith('.py'):
            return f'Error: "{file_path}" is not a Python file'
        
        command = ["python", target_dir]
        if args: command.extend(args)

        complete_process = subprocess.run(command, cwd=working_dir_abs, capture_output=True, timeout=30, text=True)

        output = []

        if complete_process.returncode != 0:
            output.append(f"Process exited with code {complete_process.returncode}")
        if not (complete_process.stdout or complete_process.stderr):
            output.append("No output produced")
        else:
            if complete_process.stdout: output.append(f'STDOUT: {complete_process.stdout}')
            if complete_process.stderr: output.append(f'STDERR: {complete_process.stderr}')

        return "\n".join(output)
    
    except Exception as e:
        return f"Error: executing Python file: {e}"

 