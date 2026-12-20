from uuid import uuid4

from fastapi import APIRouter, HTTPException

from schemas.chatbot_schema import ChatRequest, ChatResponse
from utils.logger import logger

router = APIRouter(tags=["Public Chatbot"])


@router.post("/chat", response_model=ChatResponse)
def chat_with_bot(request: ChatRequest) -> ChatResponse:
	conversation_id = request.conversation_id or str(uuid4())

	# Import lazily so the API can start even when the chatbot API key is not configured.
	try:
		from services.chatbot_services import chat

		reply = chat(request.message, conversation_id)
	except Exception as exc:
		logger.exception("chat_request_failed")
		raise HTTPException(status_code=503, detail="Chat service unavailable") from exc

	return ChatResponse(reply=reply, conversation_id=conversation_id)
