import os

import uvicorn

from tokscale_api.app import app


def main() -> None:
    host = os.getenv("TOKSCALE_HOST", "127.0.0.1")
    port = int(os.getenv("TOKSCALE_PORT", "3000"))
    uvicorn.run(app, host=host, port=port)
