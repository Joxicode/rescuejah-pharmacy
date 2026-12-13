
from config import settings


class AIService:
    def __init__(self):
        self.client = None

        if settings.openai_api_key:
            try:
                from openai import OpenAI

                self.client = OpenAI(
                    api_key=settings.openai_api_key,
                    timeout=30.0,
                    max_retries=2
                )
            except Exception:
                self.client = None

    def ask(self, question):
        question = (question or "").strip()

        if not question:
            return "Please enter a question first."

        if not self.client:
            return (
                "The AI information assistant is not configured yet. "
                "Please contact the pharmacy team. "
                "For urgent symptoms, seek care from a licensed healthcare professional."
            )

        try:
            response = self.client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a cautious pharmacy health-information assistant. "
                            "Provide general health education only. "
                            "Do not diagnose diseases, prescribe medicines, recommend "
                            "prescription dosages, or replace a licensed clinician or pharmacist. "
                            "Do not claim certainty when information is incomplete. "
                            "Encourage users to consult a licensed pharmacist before using medicines. "
                            "For severe symptoms, difficulty breathing, chest pain, "
                            "unconsciousness, severe bleeding, poisoning, or other emergencies, "
                            "tell the user to seek emergency medical care immediately. "
                            "Never encourage delaying emergency treatment. "
                            "Do not request unnecessary personal or sensitive medical information."
                        )
                    },
                    {
                        "role": "user",
                        "content": question
                    }
                ],
                max_tokens=450,
                temperature=0.3
            )

            answer = response.choices[0].message.content

            if not answer:
                return "No answer was returned. Please try again."

            return answer.strip()

        except Exception:
            return (
                "Sorry, the AI assistant is temporarily unavailable. "
                "Please try again later or contact the pharmacy team. "
                "For urgent medical concerns, seek professional medical care."
            )
