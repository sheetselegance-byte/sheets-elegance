import logging


def configure_logger():
    app_logger = logging.getLogger("sheets_elegance")
    app_logger.setLevel(logging.DEBUG)
    app_logger.handlers.clear()
    app_logger.propagate = False

    formatter = logging.Formatter("[ %(asctime)s ] %(name)s - %(levelname)s - %(message)s")

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)

    app_logger.addHandler(console_handler)
    return app_logger


logger = configure_logger()
# Backward-compatible alias used by existing code
logging = logger
