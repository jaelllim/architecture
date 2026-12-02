"""Azure Functions hosts the demo UI and API on the same HTTPS origin."""
import json
import logging
import time
from pathlib import Path
import azure.functions as func
from src.service import handle
from src.rag import generate
from src.usage import consume

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)
WEB = Path(__file__).parent / "web"


def limited_generate(*args):
    consume()
    return generate(*args)


@app.route(route="api/{endpoint}", methods=["GET", "POST"])
def api(req: func.HttpRequest, context: func.Context) -> func.HttpResponse:
    start = time.monotonic()
    body = req.get_body()
    if len(body) > 10000:
        return func.HttpResponse('{"error":"Request too large"}', status_code=413, mimetype="application/json")
    status, body = handle(req.method, "/" + req.route_params.get("endpoint", ""), body, generator=limited_generate)
    logging.info(json.dumps({"requestId": context.invocation_id, "endpoint": req.route_params.get("endpoint"),
                             "status": status, "durationMs": round((time.monotonic()-start)*1000)}))
    return func.HttpResponse(json.dumps(body, ensure_ascii=False), status_code=status,
                             mimetype="application/json", headers={"Cache-Control": "no-store"})


@app.route(route="{*asset}", methods=["GET"])
def website(req: func.HttpRequest) -> func.HttpResponse:
    path = req.route_params.get("asset", "")
    files = {"": ("index.html", "text/html"), "index.html": ("index.html", "text/html"),
             "style.css": ("style.css", "text/css"), "app.js": ("app.js", "text/javascript")}
    if path not in files:
        return func.HttpResponse("Not found", status_code=404)
    name, mime = files[path]
    return func.HttpResponse((WEB / name).read_bytes(), mimetype=mime,
                             headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-cache"})
