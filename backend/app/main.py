from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.settings import settings, validate_runtime_settings
from utils.exception_handlers import register_exception_handlers
from utils.logger import logger

from routes.admin.auth import router as auth_router
from routes.public.categories import router as public_categories_router
from routes.admin.categories import router as admin_categories_router
from routes.public.products import router as public_products_router
from routes.public.images import router as public_images_router
from routes.public.variants import router as public_variants_router
from routes.admin.products import router as admin_products_router
from routes.admin.variants import router as admin_variants_router
from routes.admin.images import router as admin_images_router
from routes.public.reviews import router as public_reviews_router
from routes.admin.reviews import router as admin_reviews_router
from routes.public.contact import router as public_contact_router
from routes.admin.messages import router as admin_messages_router
from routes.public.checkout import router as public_checkout_router
from routes.public.chatbot import router as public_chatbot_router
from routes.admin.orders import router as admin_orders_router
from routes.admin.inventory import router as admin_inventory_router
from routes.admin.customers import router as admin_customers_router
from routes.admin.dashboard import router as admin_dashboard_router


def create_app() -> FastAPI:
    validate_runtime_settings()
    app = FastAPI(title=settings.APP_NAME, version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    @app.get("/health", tags=["Health"])
    def health():
        return {"status": "ok"}

    api = settings.API_V1_PREFIX
    app.include_router(auth_router, prefix=api)

    app.include_router(public_categories_router, prefix=api)
    app.include_router(public_products_router, prefix=api)
    app.include_router(public_images_router, prefix=api)
    app.include_router(public_variants_router, prefix=api)
    app.include_router(public_reviews_router, prefix=api)
    app.include_router(public_contact_router, prefix=api)
    app.include_router(public_checkout_router, prefix=api)
    app.include_router(public_chatbot_router, prefix=api)

    app.include_router(admin_categories_router, prefix=api)
    app.include_router(admin_products_router, prefix=api)
    app.include_router(admin_variants_router, prefix=api)
    app.include_router(admin_images_router, prefix=api)
    app.include_router(admin_reviews_router, prefix=api)
    app.include_router(admin_messages_router, prefix=api)
    app.include_router(admin_orders_router, prefix=api)
    app.include_router(admin_inventory_router, prefix=api)
    app.include_router(admin_customers_router, prefix=api)
    app.include_router(admin_dashboard_router, prefix=api)

    logger.info("app_startup name=%s env=%s cors_origins=%s", settings.APP_NAME, settings.ENV, settings.cors_origins_list)
    return app


app = create_app()
