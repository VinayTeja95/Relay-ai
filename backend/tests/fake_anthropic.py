"""A local stand-in for the Claude Messages API, so tests can drive the real Agent SDK.

Each request is answered with the next scripted reply. Nothing leaves this computer.
"""

import itertools
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def text(value):
    return {"stop_reason": "end_turn", "blocks": [{"type": "text", "text": value}]}


_ids = itertools.count(1)


def calls(*requests):
    """The model asks for tools: calls(("name", {args}), ...)."""
    blocks = [{"type": "tool_use", "id": f"toolu_{next(_ids):06d}", "name": name, "input": args}
              for name, args in requests]
    return {"stop_reason": "tool_use", "blocks": blocks}


def error(status, kind):
    return {"status": status, "kind": kind}


def events(reply, model):
    usage = {"input_tokens": 100, "output_tokens": 1}
    yield "message_start", {"message": {
        "id": "msg_test", "type": "message", "role": "assistant", "model": model,
        "content": [], "stop_reason": None, "stop_sequence": None, "usage": usage}}
    for index, block in enumerate(reply["blocks"]):
        if block["type"] == "text":
            start = {"type": "text", "text": ""}
            delta = {"type": "text_delta", "text": block["text"]}
        else:
            start = block | {"input": {}}
            delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
        yield "content_block_start", {"index": index, "content_block": start}
        yield "content_block_delta", {"index": index, "delta": delta}
        yield "content_block_stop", {"index": index}
    yield "message_delta", {
        "delta": {"stop_reason": reply["stop_reason"], "stop_sequence": None},
        "usage": {"output_tokens": 50}}
    yield "message_stop", {}


class FakeAnthropic:
    def __init__(self):
        self.replies = []
        self.requests = []  # every /v1/messages body received
        self.headers = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def respond(self, status, content_type, body):
                self.send_response(status)
                self.send_header("content-type", content_type)
                self.send_header("content-length", str(len(body)))
                if status >= 400:
                    self.send_header("x-should-retry", "false")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def do_GET(self):
                self.respond(200, "application/json", b"{}")

            do_HEAD = do_GET

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                if not self.path.split("?")[0].endswith("/v1/messages"):
                    return self.respond(200, "application/json", b'{"input_tokens": 1}')
                fake.requests.append(body)
                fake.headers.append(dict(self.headers))
                reply = fake.replies.pop(0) if fake.replies else text("(no more replies)")
                if "status" in reply:
                    detail = {"type": "error",
                              "error": {"type": reply["kind"], "message": "test error"}}
                    return self.respond(reply["status"], "application/json",
                                        json.dumps(detail).encode())
                stream = "".join(
                    f"event: {name}\ndata: {json.dumps({'type': name, **data})}\n\n"
                    for name, data in events(reply, body["model"]))
                self.respond(200, "text/event-stream", stream.encode())

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def offered_tools(self):
        return sorted({tool["name"] for request in self.requests
                       for tool in request.get("tools", [])})

    def tool_results(self):
        """[(is_error, text)] for every tool result the SDK sent back to the model."""
        found = []
        for message in self.requests[-1]["messages"]:
            if message["role"] == "user" and isinstance(message["content"], list):
                for block in message["content"]:
                    if block["type"] == "tool_result":
                        content = block["content"]
                        if isinstance(content, list):
                            content = " ".join(part.get("text", "") for part in content)
                        found.append((bool(block.get("is_error")), content))
        return found
