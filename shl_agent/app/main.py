import logging

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from agent import handle_chat
from schemas import ChatRequest, ChatResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("shl-agent")

app = FastAPI(title="SHL Conversational Assessment Recommender")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    try:
        return handle_chat(req.messages)
    except Exception:
        logger.exception("chat handler failed")
        # Fail soft with a schema-valid response rather than a 500 —
        # a broken turn shouldn't break the evaluator's whole conversation.
        return JSONResponse(
            status_code=200,
            content=ChatResponse(
                reply="Sorry, I hit an internal error processing that — could you rephrase?",
                recommendations=[],
                end_of_conversation=False,
            ).model_dump(),
        )
