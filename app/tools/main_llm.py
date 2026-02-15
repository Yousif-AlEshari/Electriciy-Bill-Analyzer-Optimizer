"""
Main LLM configuration for CrewAI agents.
Uses OpenAI as the default LLM provider with settings from Django config.
"""

from django.conf import settings
from crewai import LLM


basic_llm = LLM(
    model=getattr(settings, 'OPENAI_MODEL', 'gpt-4-turbo'),
    temperature=getattr(settings, 'OPENAI_DEFAULT_TEMPERATURE', 0.7),
    api_key=getattr(settings, 'OPENAI_API_KEY', None)
)
