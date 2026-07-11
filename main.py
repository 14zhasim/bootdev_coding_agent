import os
from dotenv import load_dotenv
from openai import OpenAI
import argparse
from prompts import system_prompt
from call_function import available_functions
import json
from call_function import call_function
from sys import exit as sys_exit


def main():
    load_dotenv()
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY environment variable not set")
    
    client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key,
    )
    
    parser = argparse.ArgumentParser(description="Chatbot")
    parser.add_argument("user_prompt", type=str, help="User prompt")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    args = parser.parse_args()

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": args.user_prompt}
    ]

    done = False

    def llm_call():
        return client.chat.completions.create(
            model="openrouter/free",
            messages=messages,
            temperature=0.1,
            tools=available_functions,
        )
    
    def get_usage_stats(response):
        print("User prompt:", args.user_prompt)
        print(f"Prompt tokens: {response.usage.prompt_tokens}")
        print("Response tokens:", response.usage.completion_tokens)

    for _ in range(20):
        response = llm_call()
        if not response.usage:
            raise RuntimeError("API response appears to be malformed")
        
        message = response.choices[0].message
        messages.append(message)
        
        if args.verbose:
            get_usage_stats(response)

        if message.tool_calls:
            for tool in message.tool_calls:
                result = call_function(tool, args.verbose)
                messages.append(result)
                if not result['content']:
                    raise ValueError('no returned content from tool call')
                if args.verbose:
                    print(f"-> {result['content']}")
        else:
            print(message.content)
            done = True
            break
    
    if done:
        return
    
    print("Max tool call count complete: model unable to provide final response")

    sys_exit(1)


if __name__ == "__main__":
    main()
