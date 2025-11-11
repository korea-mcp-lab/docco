"""uvicorn 실행 스크립트."""

from __future__ import annotations

import uvicorn


def main() -> None:
    """`python -m server` 구동시 호출."""

    uvicorn.run(
        "server.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        factory=False,
    )


if __name__ == "__main__":
    main()

