from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, Provider


def create_chat_model(provider: Provider) -> BaseChatModel:
    if not LLM_API_KEY or not LLM_API_KEY.strip():
        raise ValueError("Set LLM_API_KEY in your .env file.")

    if provider == Provider.ANTHROPIC:
        return ChatAnthropic(
            model=LLM_MODEL,
            anthropic_api_key=LLM_API_KEY.strip(),
            base_url=LLM_BASE_URL,
            temperature=0,
        )

    return ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY.strip(),
        base_url=LLM_BASE_URL,
        temperature=0,
    )
