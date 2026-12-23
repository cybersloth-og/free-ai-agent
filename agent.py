import os
import requests

HERMES_API_URL = os.getenv("HERMES_API_URL", "http://localhost:11001")
NIM_MODEL_URL = os.getenv("NIM_MODEL_URL", "https://nim.nvidia.com/v1/models/nvidia/nemotron-3-34b-instruct/infer")

def call_hermes(endpoint, payload):
    try:
        response = requests.post(f"{HERMES_API_URL}{endpoint}", json=payload)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Hermes API error: {e}")
        return None

def call_nim(model_url, prompt):
    headers = {"Authorization": f"Bearer {os.getenv('NIM_API_KEY', '')}", "Content-Type": "application/json"}
    payload = {"prompt": prompt, "max_tokens": 150, "temperature": 0.7}
    try:
        response = requests.post(model_url, headers=headers, json=payload)
        return response.text
    except Exception as e:
        return f"NIM error: {e}"

def main():
    print("Starting Free AI Agent...")
    prompt = "Explain the basics of 6G technology in simple terms."
    hermes_response = call_hermes("/api/v1/chat", {"messages": [{"role": "user", "content": prompt}]})
    nim_response = call_nim(NIM_MODEL_URL, prompt)
    print("Hermes response:", hermes_response)
    print("NIM response:", nim_response)

if __name__ == "__main__":
    main()
```