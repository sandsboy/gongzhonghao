# -*- coding: utf-8 -*-
"""
本地冒烟测试用的假 LLM 服务（OpenAI 兼容），只用于验证链路，不进 Actions。

  python tests/mock_llm.py 8765
  LLM_API_BASE=http://127.0.0.1:8765/v1 LLM_API_KEY=x python scripts/rewrite.py --date ...
"""
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

PARA_POOL = [
    "先说个容易忽略的细节。摊位早上五点半就支起来了，铁板烧热到冒白烟，第一锅总要比后面快半分钟。",
    "有个数字挺说明问题。一条街两百来米，早点铺子占了十七家，其中九家只做早上六点到十点这一档。",
    "本地人有个默契。点单不说「来一份」，直接报价格和配料，老板听见就懂，手上的勺子不用停。",
    "再说个反差点。外地人排队的那家，本地人反而不去——味道没错，只是价格贵了三块。",
    "这里的讲究在火候。铁板温度差二十度，出来的口感就两样，师傅靠听声判断，不用看表。",
    "价格也有门道。同样的料，巷子里卖八块，街口卖十二块，差的是租金不是手艺。",
    "有个小技巧值得记。想吃脆的就跟老板说「多烙一会儿」，别加辣，辣味会把焦香盖住。",
    "时间上也挑。周末上午九点以后基本要等二十分钟，工作日七点半去，坐下就能端上桌。",
    "交通上很好找。地铁三号线出来走三百米，看见排长队那家就是，不用看招牌。",
    "最后说性价比。两个人四十块能吃到扶墙出，要是加一碗汤，人均也就二十五左右。",
]

TIPS = [
    "第一次去建议先点基础款，尝过再加料，别一上来就点全套。",
    "早上七点到九点是现做高峰，去晚了只剩回锅的。",
    "人均二十块左右，现金和手机都收，摊位不设最低消费。",
    "地铁三号线 C 口出，步行五分钟，巷子窄不建议开车。",
    "怕排队就避开周末上午，工作日基本不用等。",
]


def make_article(n_sections, theme):
    sections = []
    for i in range(n_sections):
        ps = [PARA_POOL[(i * 3 + j) % len(PARA_POOL)] for j in range(3)]
        sections.append({"h": "第%d个讲究：差别就在这一步" % (i + 1), "p": ps})
    return {
        "theme": theme,
        "title": "一条巷子里藏着八家早点铺，本地人用三块钱把早晨吃明白了",
        "wx_title": "一条巷子的早点江湖，三块钱吃明白",
        "subtitle": "价格差三块，味道差一整个早晨",
        "lead": [
            "天刚亮，巷口的铁板就响起来了。白气从锅里腾起来，把整条街熏得暖烘烘的。",
            "同样是早点，为什么有人愿意多走两百米？答案不在味道，在这条街的规矩里。",
        ],
        "sections": sections,
        "tips": TIPS[:5],
        "ending": "三块钱的差距，吃出来的是一整个早晨的踏实。下次早起一次就懂了。",
        "tags": ["#早点", "#巷子美食", "#城市烟火气", "#本地人才知道",
                 "#早餐攻略", "#人均二十", "#周末去哪儿"],
    }


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8", "replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {}
        prompt = ""
        for m in body.get("messages", []):
            prompt += (m.get("content") or "")
        m = re.search(r"正文分 (\d+) 个小节", prompt)
        n = int(m.group(1)) if m else 6
        theme = "美食探店"
        tm = re.search(r"栏目：(\S+)", prompt)
        if tm:
            theme = tm.group(1)
        art = make_article(n, theme)
        resp = {
            "choices": [{"message": {"role": "assistant",
                                     "content": json.dumps(art, ensure_ascii=False)}}],
            "usage": {"total_tokens": 1234},
        }
        data = json.dumps(resp, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        sys.stderr.write("[mock] " + (fmt % args) + "\n")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print("mock LLM on http://127.0.0.1:%d/v1" % port, flush=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
