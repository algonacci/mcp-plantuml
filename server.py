import re
import signal
import sys
import zlib
from pathlib import Path
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP, Image


PLANTUML_SERVER = "https://www.plantuml.com/plantuml"
OUTPUT_PATH = Path(__file__).resolve().parent / "downloads" / "plantuml"
MAX_SOURCE_BYTES = 256 * 1024
MAX_OUTPUT_BYTES = 10 * 1024 * 1024

mcp = FastMCP("mcp-plantuml", dependencies=["httpx"])


def _encode6bit(value: int) -> str:
    if value < 10:
        return chr(48 + value)
    value -= 10
    if value < 26:
        return chr(65 + value)
    value -= 26
    if value < 26:
        return chr(97 + value)
    return "-" if value == 26 else "_"


def _append3bytes(first: int, second: int, third: int) -> str:
    c1 = first >> 2
    c2 = ((first & 0x3) << 4) | (second >> 4)
    c3 = ((second & 0xF) << 2) | (third >> 6)
    c4 = third & 0x3F
    return "".join(_encode6bit(value & 0x3F) for value in (c1, c2, c3, c4))


def plantuml_encode(source: str) -> str:
    compressor = zlib.compressobj(level=9, wbits=-15)
    data = compressor.compress(source.encode("utf-8")) + compressor.flush()
    encoded = []
    for index in range(0, len(data), 3):
        chunk = data[index : index + 3]
        first = chunk[0]
        second = chunk[1] if len(chunk) > 1 else 0
        third = chunk[2] if len(chunk) > 2 else 0
        encoded.append(_append3bytes(first, second, third))
    return "".join(encoded)


def _validate_source(source: str) -> None:
    if not source.strip():
        raise ValueError("source cannot be empty")
    if "@startuml" not in source.lower():
        raise ValueError("source must contain @startuml")
    if "@enduml" not in source.lower():
        raise ValueError("source must contain @enduml")
    if len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
        raise ValueError("source exceeds the 256 KiB limit")


@mcp.tool()
def render_plantuml(source: str, filename: str = "diagram.png") -> list[Any]:
    """Render PlantUML source as PNG using the official PlantUML Server.

    Preserve the source exactly as supplied. The source must include @startuml and @enduml.
    """
    _validate_source(source)
    encoded = plantuml_encode(source)
    url = f"{PLANTUML_SERVER}/png/{encoded}"
    try:
        response = httpx.get(url, timeout=30.0)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        details = (
            exc.response.headers.get("x-plantuml-diagram-description")
            or exc.response.headers.get("x-plantuml-diagram-error")
            or f"HTTP {exc.response.status_code}"
        )
        raise ValueError(f"PlantUML rendering failed: {details}") from exc
    except httpx.RequestError as exc:
        raise ConnectionError(f"Could not reach the official PlantUML Server: {exc}") from exc

    content_type = response.headers.get("content-type", "").split(";", 1)[0]
    if content_type != "image/png":
        raise ValueError(f"PlantUML rendering failed: unexpected content type {content_type}")
    if response.headers.get("x-plantuml-diagram-error"):
        raise ValueError("PlantUML rendering failed because the source contains a syntax error")
    if len(response.content) > MAX_OUTPUT_BYTES:
        raise ValueError("Rendered PNG exceeds the 10 MiB limit")

    safe_filename = re.sub(r"[^A-Za-z0-9._-]+", "-", filename).strip("-") or "diagram.png"
    if not safe_filename.lower().endswith(".png"):
        safe_filename += ".png"
    OUTPUT_PATH.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_PATH / safe_filename
    path.write_bytes(response.content)
    metadata = {
        "success": True,
        "file_path": str(path),
        "mime_type": "image/png",
        "size_bytes": len(response.content),
        "server": PLANTUML_SERVER,
    }
    return [metadata, Image(path=path)]


def main() -> None:
    def stop_server(signum, frame) -> None:
        print("\nMCP server stopped.", file=sys.stderr, flush=True)
        raise SystemExit(130)

    signal.signal(signal.SIGINT, stop_server)
    print("MCP PlantUML server running. Press Ctrl+C to stop.", file=sys.stderr, flush=True)
    mcp.run()


if __name__ == "__main__":
    main()
