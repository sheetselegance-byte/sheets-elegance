from typing import Optional

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
	message: str = Field(..., min_length=1, max_length=2000)
	conversation_id: Optional[str] = Field(default=None, min_length=1, max_length=100)

	@field_validator("message", "conversation_id")
	@classmethod
	def strip_text(cls, value: Optional[str]) -> Optional[str]:
		if value is None:
			return None
		value = value.strip()
		if not value:
			raise ValueError("This field cannot be blank.")
		return value


class ChatResponse(BaseModel):
	reply: str
	conversation_id: str
