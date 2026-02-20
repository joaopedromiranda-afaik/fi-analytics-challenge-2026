import logging
from typing import Any, Dict

from google import genai
from google.genai import types


class GeminiClient:
    def __init__(self, api_key: str, model: str, temperature: float, max_tokens: int) -> None:
        self.api_key = api_key
        self.model_name = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        self.client = genai.Client(api_key=self.api_key)

    def chat_completion(self, system_prompt: str, user_prompt: str) -> str:
        # Gemini concatenates system and user prompts
        full_prompt = f"{system_prompt.strip()}\n\n{user_prompt.strip()}"
        
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                temperature=self.temperature,
                max_output_tokens=self.max_tokens,
            )
        )
        content = response.text
        
        logging.info("Received response from Gemini API")
        return content
