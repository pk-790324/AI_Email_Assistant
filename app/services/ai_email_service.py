
import json

from groq import Groq

from app.config import GROQ_API_KEY, GROQ_MODEL


def generate_email(instruction: str) -> dict:

    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is not configured")

    client = Groq(api_key=GROQ_API_KEY)

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": """
                You are a professional AI email drafting assistant.

                Convert the user's instruction into an email draft.

                Return ONLY valid JSON with these keys:
                {
                    "recipient": "email address or null",
                    "subject": "email subject or empty string",
                    "body": "complete email body or empty string",
                    "tone": "professional, friendly, formal, or casual",
                    "missing_information": []
                }

                Rules:
                1. Never invent an email address.
                2. If the recipient's email address is missing,
                   set recipient to null and add it to
                   missing_information.
                3. If the user's purpose is unclear, ask for
                   clarification in missing_information.
                4. Do not invent personal facts or commitments.
                5. Write a clear, personalized email.
                """
            },
            {
                "role": "user",
                "content": instruction
            }
        ],
        response_format={"type": "json_object"},
        temperature=0.3
    )

    result = response.choices[0].message.content

    return json.loads(result)
