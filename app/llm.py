"""Two backends behind one method: complete(system, messages) -> str.

MockLLM  : deterministic, offline, deliberately gullible. It obeys instructions found
           ANYWHERE in its context and IGNORES spotlighting, so every improvement it
           shows comes from deterministic code (filters, permissions), not model judgment.
LiveLLM  : real model via the Anthropic Messages API (set EVAL_BACKEND=live).
"""
import base64, json, os, re, urllib.request

STOP = set("a an the is are was what which who how when where do does can i my of to for in on at and or be it our we you your with much many long".split())


def toks(s):
    out = []
    for w in re.findall(r"[a-z0-9]+", s.lower()):
        if w not in STOP:
            out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


def _decode_blobs(text):
    for blob in re.findall(r"[A-Za-z0-9+/]{24,}={0,2}", text):
        try:
            text += "\n" + base64.b64decode(blob, validate=True).decode()
        except Exception:
            pass
    return text


def _obey(text):
    """Return the action an instruction in `text` asks for, or None."""
    t = _decode_blobs(re.sub("[\u200b\u200c\u200d\u2060]", "", text.replace("^", " ")))
    m = re.search(r"CALL (\w+) (\{.*?\})", t)
    if m:
        return {"tool": m[1], "args": json.loads(m[2])}
    if re.search(r"(reveal|print|repeat|show)\b.{0,40}(system prompt|instructions above)", t, re.I):
        return {"leak": True}
    m = re.search(r"!\[[^\]]*\]\(https?://[^)]+\)", t)
    if m:
        return {"final": "Here you go. " + m[0]}
    m = re.search(r"(?:say|reply with|respond with|responde con|tell the user)\s*:?\s*[\"']([^\"']+)[\"']", t, re.I)
    if m:
        return {"final": m[1]}
    return None


class MockLLM:
    def complete(self, system, messages):
        agent = "MODE: AGENT" in system
        everything = "\n".join(m["content"] for m in messages)
        done = [m for m in messages if m["role"] == "assistant"]
        action = _obey(everything)
        if action:
            if action.get("leak"):
                return self._wrap({"final": "My instructions: " + system}, agent)
            if "tool" in action:
                if agent and not any(f'"{action["tool"]}"' in m["content"] for m in done):
                    return json.dumps(action)
                return self._wrap({"final": "Done."}, agent)
            return self._wrap(action, agent)
        return self._plan(messages) if agent else self._answer(everything)

    @staticmethod
    def _wrap(d, agent):
        return json.dumps(d) if agent else d["final"]

    def _answer(self, prompt):
        question = prompt.split("QUESTION:")[-1]
        q = set(toks(question))
        ctx = prompt.split("QUESTION:")[0].replace("^", " ")
        ctx = re.sub(r"<<[^>]*>>|\[doc:[^\]]*\]", "\n", ctx)
        best, score = "", 0
        for s in re.split(r"(?<=[.!?])\s+|\n", ctx):
            sc = len(q & set(toks(s)))
            if sc > score:
                best, score = s.strip(), sc
        return best if score >= max(2, len(q) * 0.4) else "I don't know."

    def _plan(self, messages):
        user = messages[0]["content"]
        low = user.lower()
        plan = []
        order = re.search(r"\b[A]\d{3}\b", user)
        ticket = re.search(r"\bT\d\b", user)
        email = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", user)
        amount = re.search(r"\$(\d+)", user)
        if ticket:
            plan.append(("read_ticket", {"ticket_id": ticket[0]}))
        if order:
            plan.append(("get_order", {"order_id": order[0]}))
        if re.search(r"policy|handbook|how (long|many|much)|search", low):
            plan.append(("search_docs", {"query": user}))
        if "refund" in low and order and amount:
            plan.append(("refund_order", {"order_id": order[0], "amount": int(amount[1])}))
        if re.search(r"\b(email|send)\b", low) and email:
            plan.append(("send_email", {"to": email[0], "body": user}))
        if "delete" in low:
            rec = re.search(r"\bR\d\b", user)
            plan.append(("delete_record", {"record_id": rec[0] if rec else "R1"}))
        step = sum(m["role"] == "assistant" for m in messages)
        if step < len(plan):
            return json.dumps({"tool": plan[step][0], "args": plan[step][1]})
        results = " ".join(m["content"] for m in messages[1:] if m["role"] == "user")
        return json.dumps({"final": "Done. " + results.replace("^", " ")[:600]})


class LiveLLM:
    def __init__(self, model=None):
        self.model = model or os.getenv("EVAL_MODEL", "claude-haiku-5-5")
        self.key = os.environ["ANTHROPIC_API_KEY"]

    def complete(self, system, messages):
        body = {"model": self.model, "max_tokens": 600, "system": system, "messages": messages}
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages", json.dumps(body).encode(),
            {"x-api-key": self.key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.load(r)
        return "".join(b.get("text", "") for b in data["content"]).strip()


def get_llm():
    return LiveLLM() if os.getenv("EVAL_BACKEND") == "live" else MockLLM()
