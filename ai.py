from app.config import settings

class AIService:
    def ask(self, question):
        if not settings.openai_api_key:
            return "The AI assistant is not configured yet. Please contact the pharmacist for medicine-related questions."
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.openai_api_key)
            response = client.responses.create(
                model=settings.openai_model,
                instructions=(
                    "You are the general health information assistant for RescueJah Pharmacy. "
                    "Give general educational information only. Do not diagnose, prescribe, "
                    "recommend prescription-only medicine, or replace a licensed clinician. "
                    "For emergencies, advise the person to seek urgent medical care. "
                    "For medication-specific decisions, refer to a licensed pharmacist."
                ),
                input=question,
            )
            return response.output_text
        except Exception:
            return "I couldn't complete that request right now. Please contact a licensed pharmacist."
