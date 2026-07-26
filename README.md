# mcp-plantuml

A PNG-only MCP server for rendering PlantUML source through the official
PlantUML Server. Rendered diagrams are returned as MCP image content and saved
under `downloads/plantuml`.

## Tool

- `render_plantuml(source, filename)`

The source must contain `@startuml` and `@enduml`. The tool preserves the
source, uses the official PlantUML encoding algorithm, and does not use Kroki.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python server.py
```

## MCP Client

```json
{
  "mcpServers": {
    "plantuml": {
      "command": "python",
      "args": [
        "C:/Users/your-user/Documents/GitHub/mcp-plantuml/server.py"
      ]
    }
  }
}
```

Official server: https://www.plantuml.com/plantuml
