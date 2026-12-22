import json
from getpass import getpass
from urllib.request import Request, urlopen
from step4_tool import calculate_time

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

API_KEY = getpass("Enter Gemini API Key: ")

URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent"
question = input("Ask your question: ")


body = {
    "contents": [
        {
            "role": "user",
            "parts": [
                {"text": question}
            ]
        }
    ],

    "tools": [
        {
            "functionDeclarations": [TOOL]
        }
    ]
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
parts = result["candidates"][0]["content"]["parts"]

for part in parts:

    if "functionCall" in part:

        function = part["functionCall"]

        name = function["name"]

        args = function["args"]

        print("Function Name:", name)
        print("Arguments:", args)

        if name == "calculate_time":

            output = calculate_time(**args)

            print("Tool Result:", output)
            body["contents"].append(
                result["candidates"][0]["content"]
            )

            tool_response = {
                "name": name,
                "response": output
            }

            if "id" in function:
                tool_response["id"] = function["id"]

            body["contents"].append({
                "role": "user",
                "parts": [
                    {
                        "functionResponse": tool_response
                    }
                ]
            })

            body["systemInstruction"] = {
                "parts": [
                    {
                        "text": "Explain the tool result in simple English and Malayalam."
                    }
                ]
            }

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

            final_parts = final_result["candidates"][0]["content"]["parts"]

            for item in final_parts:
                if "text" in item:
                    print(item["text"])

    elif "text" in part:

        print(part["text"])
