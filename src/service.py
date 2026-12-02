"""Shared HTTP API for local development and Azure Functions."""
import json
import logging
from functools import lru_cache
from .rag import Corpus, ModelUnavailable, chat, generate, model_configured
from .usage import UsageLimit


@lru_cache(maxsize=1)
def corpus():
    return Corpus()


def handle(method, path, body=b"", generator=generate):
    if method == "GET" and path == "/health":
        ready = model_configured()
        return 200, {"status": "ok", "ragEnabled": ready and bool(corpus().chunks),
                     "modelConfigured": ready, "documentCount": len(corpus().docs),
                     "searchMode": "local-bm25"}
    if method == "GET" and path == "/documents":
        return 200, {"documents": [{k: d[k] for k in ("id", "category", "title", "url", "period", "historical")} for d in corpus().docs]}
    if method == "POST" and path == "/chat":
        if len(body) > 10000:
            return 413, {"error": "입력 크기를 줄여 주세요."}
        try:
            return 200, chat(json.loads(body), corpus(), generator=generator)
        except (ValueError, TypeError):
            return 400, {"error": "질문과 조건 입력 형식을 확인해 주세요."}
        except ModelUnavailable as exc:
            return 503, {"error": str(exc)}
        except UsageLimit as exc:
            return 429, {"error": str(exc)}
        except Exception:
            logging.exception("chat_failed")
            return 500, {"error": "요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요."}
    if path in ("/chat", "/documents", "/health"):
        return 405, {"error": "지원하지 않는 요청 방식입니다."}
    return 404, {"error": "요청한 경로가 없습니다."}
