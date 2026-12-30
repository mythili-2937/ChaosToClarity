from dotenv import load_dotenv
from google import genai
import os

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

model = os.getenv("GEMINI_MODEL")

print("API key configured:", bool(os.getenv("GEMINI_API_KEY")))
print("Selected model:", model)

try:
    response = client.models.generate_content(
        model=model,
        contents="Say hello in one sentence."
    )
    print(response.text)

except Exception as e:
    print(type(e).__name__, str(e))