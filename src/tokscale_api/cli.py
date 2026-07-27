import os

from dotenv import load_dotenv
import uvicorn


def main() -> None:
    from tokscale_api.app import app

    load_dotenv()

    host = os.getenv("TOKSCALE_HOST", "127.0.0.1")
    port = int(os.getenv("TOKSCALE_PORT", "3000"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
