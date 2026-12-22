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

while True:

    question = input("You: ")

    if question.lower() == "exit":
        print("Agent stopped")
        break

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

    with urlopen(request, timeout=60) as response:
        result = json.load(response)

        content = result["candidates"][0]["content"]

    memory.append(content)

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

                final_request = Request(
                    URL,
                    data=json.dumps(body).encode(),
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": API_KEY
                    }
                )

                with urlopen(final_request, timeout=60) as response:
                    final_result = json.load(response)

                final_content = final_result["candidates"][0]["content"]

                memory.append(final_content)

                for item in final_content["parts"]:
                    if "text" in item:
                        print("AI:", item["text"])

        elif "text" in part:

            print("AI:", part["text"])

    with open(MEMORY_FILE, "w", encoding="utf-8") as file:
        json.dump(memory, file, ensure_ascii=False, indent=4)

    print("Memory saved successfully!")