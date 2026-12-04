import uvicorn

from .config import Settings


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=Settings().backend_port,
        access_log=False,
    )
