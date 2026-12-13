from dataclasses import dataclass
from typing import Any

from langchain_openai import ChatOpenAI

from ingredia.agent.checkpointing import make_checkpointer
from ingredia.agent.chef import build_chef_agent
from ingredia.agent.tools import tavily_search_fn
from ingredia.config import Settings
from ingredia.extraction import IngredientExtractor
from ingredia.parsing import build_text_parser
from ingredia.vision.detector import build_detector


@dataclass(frozen=True)
class Services:
    """Model-backed collaborators. Injected in tests; built from settings in production."""

    text_parser: IngredientExtractor
    detector: IngredientExtractor
    chef_agent: Any
    max_upload_bytes: int


def build_services(settings: Settings) -> Services:
    api_key = settings.openai_api_key.get_secret_value()
    chef_model = ChatOpenAI(model=settings.chef_model, api_key=api_key)
    return Services(
        text_parser=build_text_parser(chef_model),
        detector=build_detector(ChatOpenAI(model=settings.vision_model, api_key=api_key)),
        chef_agent=build_chef_agent(
            chef_model,
            tavily_search_fn(settings.tavily_api_key.get_secret_value()),
            checkpointer=make_checkpointer(settings.database_url),
        ),
        max_upload_bytes=settings.max_upload_bytes,
    )
