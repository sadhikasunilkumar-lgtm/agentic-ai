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



memory = []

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

    answer = result["candidates"][0]["content"]["parts"][0]["text"]

    print("AI:", answer)

    memory.append({
        "role": "model",
        "parts": [
            {"text": answer}
        ]
    })