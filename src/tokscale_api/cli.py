import os

from dotenv import load_dotenv
import uvicorn

from tokscale_api.__about__ import __version__


def main() -> None:
    from tokscale_api.app import app

    load_dotenv()

    host = os.getenv("TOKSCALE_HOST", "127.0.0.1")
    port = int(os.getenv("TOKSCALE_PORT", "3000"))
    print(f"tokscale-api v{__version__}!")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
