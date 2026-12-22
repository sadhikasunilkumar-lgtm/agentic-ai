from openai import OpenAI

client = OpenAI()

response = client.responses.create(
    model="gpt-4.1-mini",
    input="What is Artificial Intelligence?"
)

print(response.output_text)