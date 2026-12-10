from config import settings

class AIService:
    def __init__(self):
        self.client = None
        if settings.openai_api_key:
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=settings.openai_api_key)
            except Exception:
                self.client = None

    def ask(self, question):
        question = (question or '').strip()
        if not question:
            return 'Enter a question first.'
        if not self.client:
            return ('The AI information assistant is not configured yet. Please contact the pharmacy team. '
                    'For urgent symptoms, seek care from a licensed healthcare professional.')
        response = self.client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {'role': 'system', 'content': (
                    'You provide general, cautious health education only. Do not diagnose, prescribe, '
                    'recommend prescription doses, or replace a licensed clinician or pharmacist. '
                    'Encourage emergency care for red-flag symptoms and advise consulting a pharmacist '
                    'before using medicines. Clearly state uncertainty.'
                )},
                {'role': 'user', 'content': question},
            ],
            max_tokens=450,
        )
        return response.choices[0].message.content or 'No answer was returned.'
