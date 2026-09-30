# -*- coding: utf-8 -*-
"""
统一 LLM 客户端：只依赖标准库。

支持两类后端，按优先级取第一个配上的：

  A. OpenAI 兼容 chat/completions（同步、文本进文本出，最适合长文生成）
     1. LLM_API_BASE + LLM_API_KEY + LLM_MODEL   —— 任意兼容端点
        （DeepSeek / 通义 / Kimi / 自建网关 / Cursor 中转 都填这组）
     2. GITHUB_TOKEN  —— GitHub Models，Actions 里 permissions: models: read 即可免费用
        （这是真正的 chat completions 接口，长文生成最稳，推荐兜底）

  B. Cursor Cloud Agents API（异步、代理编排，非对话接口）
     3. CURSOR_API_KEY  —— 见 https://cursor.com/cn/docs/cloud-agent/api/endpoints
        POST /v1/agents 创建代理并跑首轮 → 轮询 run 直到 FINISHED → 读 result。
        ⚠️ 它不是 chat/completions：没有流式对话、每次调用会在你账号里新建一个代理。
        result 字段在正常文本问答时是最终产出；若返回的是「摘要」而非完整正文，
        请改用上面 A.2 的 GitHub Models（不设置 CURSOR_API_KEY 即自动回落）。

一个都配不上时 pick_channel() 返回 None，调用方降级（本工程是「只出候选，不出成稿」）。
"""
import base64
import json
import os
import re
import time
import urllib.error
import urllib.request

UA = "rmrb-picker-cloud/1.0 (+github actions)"


def pick_channel():
    """返回 (name, base, key, model) 或 None。"""
    # A.1 自定义 OpenAI 兼容端点（最高优先级，显式配置）
    base = (os.environ.get("LLM_API_BASE") or "").strip()
    key = (os.environ.get("LLM_API_KEY") or "").strip()
    if base and key:
        return ("openai", base.rstrip("/"), key,
                (os.environ.get("LLM_MODEL") or "gpt-4o-mini").strip())

    # B. Cursor Cloud Agents API（用户有 Cursor key 时优先用）
    ckey = (os.environ.get("CURSOR_API_KEY") or "").strip()
    if ckey:
        cbase = (os.environ.get("CURSOR_API_BASE") or "https://api.cursor.com").strip()
        # 模型列表是动态的（composer-2 已被 composer-2.5 取代，硬编码会 400 invalid_model）。
        # 留空 = 创建代理时不传 model 字段，走「用户→团队→系统」默认模型，最稳。
        return ("cursor", cbase.rstrip("/"), ckey,
                (os.environ.get("CURSOR_MODEL") or "").strip())

    # A.2 GitHub Models（OpenAI 兼容 chat completions，免费，最稳的兜底）
    tok = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    if tok:
        return ("openai", "https://models.github.ai/inference", tok,
                (os.environ.get("GH_MODEL") or "openai/gpt-4o-mini").strip())

    return None


# --------------------------------------------------------------------------
# OpenAI 兼容（chat/completions）
# --------------------------------------------------------------------------
def _post_json(url, payload, headers, timeout):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _post_raw(url, payload, headers, timeout):
    """返回 (status, 原始响应文本)。HTTPError 也正常返回状态码与 body，便于诊断。"""
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            pass
        return e.code, body


def _openai_chat(base, key, model, messages, temperature, max_tokens, timeout, retries):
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
        status, body = _post_raw(url, payload, headers, timeout)
        # 先判状态码：非 2xx 直接报清楚（含 body 片段）
        if status is None or status >= 400:
            last = "HTTP %s，响应体前200字: %s" % (status, (body or "")[:200])
            if status == 429 or (status or 0) >= 500:
                if attempt < retries - 1:
                    time.sleep(5 * (attempt + 1))
                    continue
            break
        # 2xx 但 body 不是 JSON：把原始内容报出来（GitHub Models 曾返回 200 + 纯文本 "OK"）
        try:
            r = json.loads(body)
        except Exception:
            last = "响应非 JSON（status=%s，Content 前200字: %s）" % (status, (body or "")[:200])
            if attempt < retries - 1:
                time.sleep(5 * (attempt + 1))
                continue
            break
        try:
            return r["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            last = "响应结构异常: " + json.dumps(r, ensure_ascii=False)[:200]
            break
    raise RuntimeError("OpenAI 兼容调用失败[base=%s, model=%s]: %s" % (base, model, last))


# --------------------------------------------------------------------------
# Cursor Cloud Agents API（异步代理）
# --------------------------------------------------------------------------
def _cursor_auth(key):
    token = base64.b64encode((key + ":").encode("utf-8")).decode("ascii")
    return "Basic " + token


def _cursor_http(method, url, key, payload=None, timeout=60):
    headers = {"User-Agent": UA, "Authorization": _cursor_auth(key)}
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
    else:
        req = urllib.request.Request(url, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _messages_to_text(messages):
    """Cursor 没有 messages 数组，把多轮对话压成一段带角色标记的文本。"""
    parts = []
    for m in messages or []:
        role = m.get("role", "user")
        c = m.get("content", "")
        if role == "system":
            parts.append("【系统指令】\n" + c)
        elif role == "user":
            parts.append("【用户】\n" + c)
        elif role == "assistant":
            parts.append("【助手前文】\n" + c)
        else:
            parts.append("【%s】\n%s" % (role, c))
    return "\n\n".join(parts)


def _cursor_generate(text, base, key, model, timeout=600, retries=3):
    """发一个一次性文本生成任务给 Cursor 云端代理，轮询直到 FINISHED 返回 result。"""
    last = ""
    for attempt in range(retries):
        try:
            payload = {
                "name": "rmrb-rewrite",
                "prompt": {"text": text},
                "mode": "agent",
            }
            if model:
                payload["model"] = {"id": model}
            # 创建代理的响应实测经常 >60s（云端要起虚拟机、排队），必须放宽
            created = _cursor_http("POST", base + "/v1/agents", key, payload, timeout=240)
            agent_id = created["agent"]["id"]
            run_id = created["run"]["id"]
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            last = "创建代理 HTTP %s %s" % (e.code, body)
            if e.code == 429:
                time.sleep(15 * (attempt + 1)); continue
            if 400 <= e.code < 500 and e.code != 429:
                break
            time.sleep(10 * (attempt + 1)); continue
        except Exception as e:
            last = "创建代理 %s: %s" % (type(e).__name__, e)
            time.sleep(8 * (attempt + 1)); continue

        # 轮询 run 状态
        run_url = "%s/v1/agents/%s/runs/%s" % (base, agent_id, run_id)
        waited = 0
        step = 8
        while waited < timeout:
            try:
                run = _cursor_http("GET", run_url, key, timeout=30)
            except Exception as e:
                last = "轮询 %s: %s" % (type(e).__name__, e)
                time.sleep(step); waited += step; continue
            st = run.get("status")
            if st == "FINISHED":
                return run.get("result") or ""
            if st in ("FAILED", "CANCELLED", "EXPIRED"):
                last = "代理运行结束但非正常: status=%s, result=%s" % (st, run.get("result", ""))
                break
            time.sleep(step); waited += step
        else:
            last = "超时未结束（%ss）status 仍在进行" % timeout
        if attempt < retries - 1:
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("Cursor 生成失败[%s/%s]: %s" % (base, model, last))


# --------------------------------------------------------------------------
# 对外统一入口
# --------------------------------------------------------------------------
def chat(messages, temperature=0.85, max_tokens=4096, timeout=240, retries=3, channel=None):
    """返回助手文本。失败抛 RuntimeError（带通道名与最后一次错误）。"""
    ch = channel or pick_channel()
    if not ch:
        raise RuntimeError("no-llm-channel: 未配置任何 LLM 通道")
    name, base, key, model = ch

    if name == "cursor":
        # 异步代理模式：放宽超时（云端代理跑长文可能要一两分钟）
        return _cursor_generate(_messages_to_text(messages), base, key, model,
                                timeout=max(timeout, 600), retries=retries)

    # OpenAI 兼容
    return _openai_chat(base, key, model, messages, temperature, max_tokens, timeout, retries)


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


def _strip_fence(text):
    m = _FENCE.search(text or "")
    if m:
        return m.group(1).strip()
    t = (text or "").strip()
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
