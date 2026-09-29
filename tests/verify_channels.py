# -*- coding: utf-8 -*-
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import llm

print("== 通道选择 ==")
print("1) 无配置   ->", llm.pick_channel())
os.environ["CURSOR_API_KEY"] = "key_test"
print("2) CURSOR   ->", llm.pick_channel())
del os.environ["CURSOR_API_KEY"]
os.environ["LLM_API_BASE"] = "https://api.example.com/v1"
os.environ["LLM_API_KEY"] = "sk-x"
os.environ["LLM_MODEL"] = "gpt-4o-mini"
print("3) LLM_BASE ->", llm.pick_channel())
del os.environ["LLM_API_BASE"]; del os.environ["LLM_API_KEY"]; del os.environ["LLM_MODEL"]
os.environ["GITHUB_TOKEN"] = "ghp_test"
print("4) GH_TOKEN ->", llm.pick_channel())
del os.environ["GITHUB_TOKEN"]

print("\n== 消息压平 ==")
print(llm._messages_to_text([
    {"role": "system", "content": "你是改写助手"},
    {"role": "user", "content": "把这段改写得口语化"},
]))

print("\n== Cursor 异步链路（连本地 mock:8766）==")
os.environ["CURSOR_API_KEY"] = "test"
os.environ["CURSOR_API_BASE"] = "http://127.0.0.1:8766"
os.environ["CURSOR_MODEL"] = "composer-2"
os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ["no_proxy"] = "127.0.0.1,localhost"
try:
    out = llm.chat([{"role": "user", "content": "请输出一个 JSON 对象表示选题"}], timeout=600)
    print("chat 返回前80字:", out[:80].replace("\n", " "))
    j = llm.chat_json([{"role": "user", "content": "请输出一个 JSON 对象表示选题"}], timeout=600)
    print("chat_json 解析成功, keys:", list(j.keys()))
except Exception as e:
    print("ERR:", type(e).__name__, e)
