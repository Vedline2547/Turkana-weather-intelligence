
import requests


OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5:3b"


def generate_answer(prompt, system=None):
    """
    Send a prompt to the local Ollama model and return its response.
    """

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2
        }
    }

    if system:
        payload["system"] = system

    try:
        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=120
        )

        response.raise_for_status()

        result = response.json()
        return result.get("response", "").strip()

    except requests.exceptions.ConnectionError:
        return "The climate assistant cannot connect to Ollama. Please ensure Ollama is running."

    except requests.exceptions.Timeout:
        return "The climate assistant took too long to respond. Please try again."

    except requests.exceptions.RequestException as error:
        return f"An error occurred while contacting the language model: {error}"
