from urllib.error import HTTPError, URLError
import os
from pathlib import Path
import json
from gemini_key import get_gemini_key
from urllib.request import Request, urlopen
from step4_tool import calculate_time
from step9_tools import get_date, get_time

TOOL = {
    "name": "calculate_time",

    "description": "Calculate study time for each subject",

    "parameters": {
        "type": "OBJECT",

        "properties": {

            "total": {
                "type": "INTEGER",
                "description": "Total available minutes"
            },

            "break_minutes": {
                "type": "INTEGER",
                "description": "Break time in minutes"
            },

            "subjects": {
                "type": "INTEGER",
                "description": "Number of subjects"
            }
        },

        "required": [
            "total",
            "break_minutes",
            "subjects"
        ]
    }
}
DATE_TOOL = {
    "name": "get_date",
    "description": "Get the current date and day",
    "parameters": {
        "type": "OBJECT",
        "properties": {}
    }
}

TIME_TOOL = {
    "name": "get_time",
    "description": "Get the current local time",
    "parameters": {
        "type": "OBJECT",
        "properties": {}
    }
}
API_KEY = get_gemini_key()


URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent"



MEMORY_FILE = Path(__file__).with_name("memory.json")

if MEMORY_FILE.exists():

    with open(MEMORY_FILE, "r", encoding="utf-8") as file:
        memory = json.load(file)

    print("Previous memory loaded!")

else:

    memory = []

    print("New memory created!")


def send_request(request):

    try:
        with urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))

        candidates = result["candidates"]
        content = candidates[0]["content"]
        parts = content["parts"]
        if not isinstance(parts, list) or not parts:
            raise ValueError("Missing response parts")

        for part in parts:
            if not isinstance(part, dict):
                raise ValueError("Invalid response part")
            if "functionCall" in part:
                call = part["functionCall"]
                if not isinstance(call, dict) or not isinstance(call.get("name"), str):
                    raise ValueError("Invalid function call")
            elif not isinstance(part.get("text"), str):
                raise ValueError("Missing response text")

        return content

    except HTTPError as error:

        if error.code == 401:
            print("Invalid API Key")

        elif error.code == 429:
            print("API usage limit reached")

        elif error.code == 403:
            print("Permission denied")

        else:
            print("API Error:", error.code)

    except URLError:
        print("Check your internet connection")

    except TimeoutError:
        print("Request timed out")

    except (KeyError, IndexError, TypeError, ValueError):
        print("Invalid AI response")

    return None


while True:

    question = input("You: ")

    if question.lower() == "exit":
        print("Agent stopped")
        break
    previous_length = len(memory)
    memory.append({
        "role": "user",
        "parts": [
            {"text": question}
        ]
    })


    body = {
        "contents": memory,
        "tools": [
            {
                "functionDeclarations": [TOOL, DATE_TOOL, TIME_TOOL]
            }
        ],

        "systemInstruction": {
            "parts": [
                {
                    "text": "You are a helpful AI assistant. Use conversation history and reply in English and Malayalam."
                }
            ]
        }
    }

    request = Request(
        URL,
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": API_KEY
        }
    )

    content = send_request(request)

    if content is None:
        del memory[previous_length:]
        continue

    memory.append(content)
    turn_failed = False

    for part in content["parts"]:

        if "functionCall" in part:

            function = part["functionCall"]

            name = function["name"]
            args = function.get("args") or {}

            print("Tool Selected:", name)
            print("Arguments:", args)

            available_tools = {
                "calculate_time": calculate_time,
                "get_date": get_date,
                "get_time": get_time
            }

            if name in available_tools:

                try:
                    output = available_tools[name](**args)
                except (TypeError, ValueError) as error:
                    output = {"error": str(error)}

                print("Tool Result:", output)

                tool_response = {
                    "name": name,
                    "response": output
                }

                if "id" in function:
                    tool_response["id"] = function["id"]

                memory.append({
                    "role": "user",
                    "parts": [
                        {
                            "functionResponse": tool_response
                        }
                    ]
                })

                final_body = {
                    "contents": memory,
                    "tools": [
                        {
                            "functionDeclarations": [TOOL, DATE_TOOL, TIME_TOOL]
                        }
                    ],
                    "systemInstruction": body["systemInstruction"]
                }

                final_request = Request(
                    URL,
                    data=json.dumps(final_body).encode(),
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": API_KEY
                    }
                )

                final_content = send_request(final_request)

                if final_content is None:
                    turn_failed = True
                    break

                memory.append(final_content)

                for item in final_content["parts"]:
                    if "text" in item:
                        print("AI:", item["text"])

        elif "text" in part:

            print("AI:", part["text"])

    if turn_failed:
        del memory[previous_length:]
        continue

    with open(MEMORY_FILE, "w", encoding="utf-8") as file:
        json.dump(memory, file, ensure_ascii=False, indent=4)

    print("Memory saved successfully!")