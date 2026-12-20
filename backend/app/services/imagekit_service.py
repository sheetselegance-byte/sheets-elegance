from __future__ import annotations

import base64
from typing import Any

from imagekitio import ImageKit

from config.settings import settings
from utils.exception_handlers import AppException

from utils.logger import logger


class ImageKitService:
    def __init__(self) -> None:
        self._client: ImageKit | None = None

    def _ensure_configured(self) -> None:
        missing = []
        if not settings.IMAGEKIT_PRIVATE_KEY:
            missing.append("IMAGEKIT_PRIVATE_KEY")
        if not settings.IMAGEKIT_PUBLIC_KEY:
            missing.append("IMAGEKIT_PUBLIC_KEY")
        if not settings.IMAGEKIT_URL_ENDPOINT:
            missing.append("IMAGEKIT_URL_ENDPOINT")
        if missing:
            logger.error("imagekit_config_error missing=%s", ",".join(missing))
            raise AppException("Image storage is not configured", status_code=503)


    @property
    def client(self) -> ImageKit:
        self._ensure_configured()
        if self._client is None:
            self._client = ImageKit(private_key=settings.IMAGEKIT_PRIVATE_KEY)
        return self._client

    def upload_image(self, *, file_bytes: bytes, file_name: str, folder: str, tags: list[str] | None = None) -> dict[str, Any]:
        self._ensure_configured()
        try:
            # SDK accepts bytes/str; use base64 data URI for reliability
            encoded = base64.b64encode(file_bytes).decode("utf-8")
            payload = f"data:image/webp;base64,{encoded}"
            resp = self.client.files.upload(
                file=payload,
                file_name=file_name,
                folder=folder,
                use_unique_file_name=True,
                tags=tags or [],
            )
            # resp is pydantic model
            data = resp.model_dump() if hasattr(resp, "model_dump") else dict(resp)
            logger.info("imagekit_upload_success file_id=%s path=%s folder=%s", data.get("file_id"), data.get("file_path"), folder)
            return data
        except AppException:
            raise
        except Exception as exc:
            logger.exception("imagekit_upload_failed folder=%s file_name=%s", folder, file_name)
            raise AppException("Image storage is unavailable", status_code=502) from exc


    def delete_file(self, file_id: str) -> None:
        self._ensure_configured()
        try:
            self.client.files.delete(file_id=file_id)
            logger.info("imagekit_delete_success file_id=%s", file_id)
        except Exception as exc:
            logger.exception("imagekit_delete_failed file_id=%s", file_id)
            raise


imagekit_service = ImageKitService()
