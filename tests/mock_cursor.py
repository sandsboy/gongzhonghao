# -*- coding: utf-8 -*-
"""Cursor Cloud Agents API 的本地 mock：实现 /v1/agents 与 run 轮询，便于离线验证 llm.py 的异步通道。"""
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n).decode("utf-8", "replace")
        if self.path == "/v1/agents":
            p = json.loads(raw)
            text = p["prompt"]["text"]
            # 根据 prompt 里是否要求 JSON 来构造返回，模拟代理「最终产出」
            m = re.search(r"\{.*\}", text, re.S)
            if "JSON" in text or "json" in text:
                result = json.dumps({
                    "title": "金秋探店：本地豆腐的三种吃法",
                    "body_head": "秋天最适合热乎乎的豆制品。",
                    "sections": [{"h": "嫩豆腐", "p": "蛋白质和钙含量高。"}],
                }, ensure_ascii=False)
            else:
                result = "（mock 代理产出）已按要求完成：%s" % text[:40]
            self._send(200, {
                "agent": {"id": "bc-mock-0001", "status": "ACTIVE"},
                "run": {"id": "run-mock-0001", "status": "RUNNING"},
            })
            # 把 result 存起来供 GET 轮询返回
            H.RESULT = result
        else:
            self._send(404, {"error": "unknown"})

    def do_GET(self):
        if re.match(r"/v1/agents/[^/]+/runs/[^/]+$", self.path):
            self._send(200, {
                "id": "run-mock-0001", "agentId": "bc-mock-0001",
                "status": "FINISHED", "result": getattr(H, "RESULT", "无结果"),
            })
        else:
            self._send(404, {"error": "unknown"})


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8766), H).serve_forever()
