from uuid import uuid4

from fastapi import APIRouter, HTTPException

from schemas.chatbot_schema import ChatRequest, ChatResponse

router = APIRouter(tags=["Public Chatbot"])


@router.post("/chat", response_model=ChatResponse)
def chat_with_bot(request: ChatRequest) -> ChatResponse:
	conversation_id = request.conversation_id or str(uuid4())

	# Import lazily so the API can start even when the chatbot API key is not configured.
	try:
		from services.chatbot_services import chat

		reply = chat(request.message, conversation_id)
	except ValueError as exc:
		raise HTTPException(status_code=503, detail=str(exc)) from exc

	return ChatResponse(reply=reply, conversation_id=conversation_id)
