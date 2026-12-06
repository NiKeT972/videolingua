"""ASGI entry point: uvicorn videolingua.main:app"""

import logging

from videolingua.api import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
app = create_app()
