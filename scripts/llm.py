# -*- coding: utf-8 -*-
"""
统一 LLM 客户端：只依赖标准库，走 OpenAI 兼容的 /chat/completions。

通道优先级（谁配了用谁，配多个时取优先级最高的）：
  1. LLM_API_BASE   + LLM_API_KEY   + LLM_MODEL    —— 任意 OpenAI 兼容端点
     （Cursor 中转、DeepSeek、通义、Kimi、自建网关都填这一组）
  2. CURSOR_API_KEY + CURSOR_API_BASE(默认 https://api.cursor.ai/v1) + CURSOR_MODEL
  3. GITHUB_TOKEN   —— GitHub Models，Actions 里 permissions: models: read 即可免费用

一个都配不上时 pick_channel() 返回 None，调用方降级（本工程是「只出候选，不出成稿」）。
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

UA = "rmrb-picker-cloud/1.0 (+github actions)"


def pick_channel():
    """返回 (name, base, key, model) 或 None。"""
    base = (os.environ.get("LLM_API_BASE") or "").strip()
    key = (os.environ.get("LLM_API_KEY") or "").strip()
    if base and key:
        return ("custom", base.rstrip("/"), key,
                (os.environ.get("LLM_MODEL") or "gpt-4o-mini").strip())

    ckey = (os.environ.get("CURSOR_API_KEY") or "").strip()
    if ckey:
        cbase = (os.environ.get("CURSOR_API_BASE") or "https://api.cursor.ai/v1").strip()
        return ("cursor", cbase.rstrip("/"), ckey,
                (os.environ.get("CURSOR_MODEL") or "gpt-4o-mini").strip())

    tok = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    if tok:
        return ("github-models", "https://models.github.ai/inference", tok,
                (os.environ.get("GH_MODEL") or "openai/gpt-4o-mini").strip())

    return None


def _post(url, payload, headers, timeout):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def chat(messages, temperature=0.85, max_tokens=4096, timeout=240, retries=3, channel=None):
    """返回助手文本。失败抛 RuntimeError（已带通道名与最后一次错误）。"""
    ch = channel or pick_channel()
    if not ch:
        raise RuntimeError("no-llm-channel: 未配置任何 LLM 通道")
    name, base, key, model = ch
    url = base + "/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + key,
        "User-Agent": UA,
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    last = ""
    for attempt in range(retries):
        try:
            r = _post(url, payload, headers, timeout)
            try:
                return r["choices"][0]["message"]["content"]
            except (KeyError, IndexError):
                last = "响应结构异常: " + json.dumps(r, ensure_ascii=False)[:300]
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            last = "HTTP %s %s" % (e.code, body)
            # 429/5xx 退避重试；4xx（除 429）直接放弃
            if e.code != 429 and 400 <= e.code < 500:
                break
        except Exception as e:
            last = "%s: %s" % (type(e).__name__, e)
        if attempt < retries - 1:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("LLM 调用失败[%s/%s]: %s" % (name, model, last))


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


def _strip_fence(text):
    m = _FENCE.search(text or "")
    if m:
        return m.group(1).strip()
    t = (text or "").strip()
    # 没有围栏时，截取第一个 { 到最后一个 }
    i, j = t.find("{"), t.rfind("}")
    if i >= 0 and j > i:
        return t[i:j + 1]
    return t


def chat_json(messages, temperature=0.7, max_tokens=4096, timeout=240, retries=3, channel=None):
    """要求模型输出 JSON，解析失败按重试次数重来。"""
    msgs = list(messages)
    msgs.append({"role": "system",
                 "content": "只输出一个 JSON 对象，不要任何解释、不要 Markdown 代码围栏。"})
    last = ""
    for attempt in range(retries):
        raw = chat(msgs, temperature=temperature, max_tokens=max_tokens,
                   timeout=timeout, retries=1, channel=channel)
        try:
            return json.loads(_strip_fence(raw))
        except Exception as e:
            last = "%s | 原文前300字: %s" % (e, (raw or "")[:300])
            if attempt < retries - 1:
                time.sleep(3)
    raise RuntimeError("JSON 解析失败: %s" % last)
