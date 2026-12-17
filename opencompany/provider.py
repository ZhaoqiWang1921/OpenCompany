"""Model platforms, list prices and HTTP adapters. Pure text: no tools or retries."""
from dataclasses import asdict, dataclass
import json
import re
import urllib.error
import urllib.request


@dataclass(frozen=True)
class Tier:
    model: str
    input_rate: int  # hundredths of a microdollar per token = USD per 1M tokens × 100
    output_rate: int
    salary: int  # total input + output ceiling per task
    output: int


LIMITS = {"standard": (14000, 3000), "senior": (20000, 5000)}

# Standard pay-as-you-go USD list prices per 1M tokens (input, output), read from each
# pricing page on 2026-12-15. No cache, batch or regional adjustments. Check before use.
PLATFORMS = {
    "openai": dict(
        name="OpenAI", api="openai", base_url="https://api.openai.com/v1",
        pricing="https://developers.openai.com/api/docs/pricing",
        models=(("gpt-5.4-mini", "0.75", "4.50"), ("gpt-5.4", "2.50", "15"))),
    "anthropic": dict(
        name="Anthropic", api="anthropic", base_url="https://api.anthropic.com/v1",
        pricing="https://platform.claude.com/docs/en/about-claude/pricing",
        models=(("claude-haiku-5-5", "0.10", "0.50"), ("claude-opus-5-5", "4", "20"))),
    # Flash is $0.75 / $3.75 until 2026-12-31; the 2027 price is used so spend is never understated.
    "gemini": dict(
        name="Google Gemini", api="chat", base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        pricing="https://ai.google.dev/gemini-api/docs/pricing",
        models=(("gemini-3.8-flash", "1.50", "7.50"), ("gemini-3.1-pro-preview", "2", "12"))),
    # Peak-hour prices. Off-peak is half.
    "deepseek": dict(
        name="DeepSeek", api="chat", base_url="https://api.deepseek.com",
        pricing="https://api-docs.deepseek.com/quick_start/pricing",
        models=(("deepseek-flash", "0.30", "1.20"), ("deepseek-v4-pro", "1.32", "3.96"))),
    "xai": dict(
        name="xAI Grok", api="chat", base_url="https://api.x.ai/v1",
        pricing="https://docs.x.ai/docs/models",
        models=(("grok-4.20-0309-non-reasoning", "1.25", "2.50"), ("grok-4.7", "2", "6"))),
    "mistral": dict(
        name="Mistral", api="chat", base_url="https://api.mistral.ai/v1",
        pricing="https://docs.mistral.ai/inference/pricing",
        models=(("mistral-small-latest", "0.15", "0.60"), ("mistral-large-latest", "0.70", "2.10"))),
    "qwen": dict(
        name="阿里云百炼 Qwen", api="chat", base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        pricing="https://www.alibabacloud.com/help/en/model-studio/model-pricing",
        models=(("qwen3.8-flash", "0.15", "0.47"), ("qwen4-max", "1.50", "4.50"))),
    "zai": dict(
        name="智谱 Z.ai", api="chat", base_url="https://api.z.ai/api/paas/v4",
        pricing="https://docs.z.ai/guides/overview/pricing",
        models=(("glm-5.3-flash", "0.15", "0.50"), ("glm-5.4", "1.40", "4.40"))),
    "groq": dict(
        name="Groq", api="chat", base_url="https://api.groq.com/openai/v1",
        pricing="https://console.groq.com/docs/models",
        models=(("openai/gpt-oss-20b", "0.17", "0.36"), ("openai/gpt-oss-120b", "0.33", "0.71"))),
    # The platforms below take the model and its price from the operator.
    "openrouter": dict(
        name="OpenRouter", api="chat", base_url="https://openrouter.ai/api/v1",
        pricing="https://openrouter.ai/models"),
    "ollama": dict(name="Ollama（本机）", api="chat", base_url="http://localhost:11434/v1"),
    "custom": dict(name="自定义（OpenAI 兼容）", api="chat"),
}


def rate(price):
    if not isinstance(price, str) or not re.fullmatch(r"[0-9]{1,4}(\.[0-9]{1,2})?", price):
        raise ValueError("请输入每百万 tokens 的美元价格，最多两位小数")
    dollars, _, cents = price.partition(".")
    return int(dollars) * 100 + int(cents.ljust(2, "0"))


def tiers(models):
    return {name: Tier(model, rate(i), rate(o), *LIMITS[name])
            for name, (model, i, o) in zip(LIMITS, models)}


TIERS = tiers(PLATFORMS["openai"]["models"])


def connection(id_, platform="openai", base_url=None, model=None, input_price=None, output_price=None):
    """One API account as stored with a project. Never contains the key."""
    if not isinstance(platform, str) or platform not in PLATFORMS:
        raise ValueError("未知平台")
    p = PLATFORMS[platform]
    models = p.get("models")
    selected = bool(models and model is not None)
    if selected:
        match = next((item for item in models if item[0] == model), None)
        if not match:
            raise ValueError("模型不属于所选平台")
        # Both task sizes use the selected model's own rates.
        models = (match, match)
    if not models:
        if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9._:/@-]{1,120}", model):
            raise ValueError("请填写模型 ID")
        free = platform == "ollama"
        models = ((model, "0" if free else input_price, "0" if free else output_price),) * 2
    url = p.get("base_url")
    if not url:
        if not isinstance(base_url, str) or not re.fullmatch(
                r"(https://[A-Za-z0-9.-]+|http://(localhost|127\.0\.0\.1))(:[0-9]{1,5})?(/[A-Za-z0-9._/-]*)?",
                base_url) or len(base_url) > 200:
            raise ValueError("接口地址须为 https，或本机的 http 地址")
        url = base_url.rstrip("/")
    return dict(id=id_, platform=platform, fixed=selected or not p.get("models"), name=p["name"], api=p["api"], base_url=url,
                pricing=p.get("pricing"), keyless=url.startswith("http://"),
                tiers={k: asdict(v) for k, v in tiers(models).items()})


def cost(tier, inputs, outputs):
    return (tier.input_rate * inputs + tier.output_rate * outputs + 99) // 100


def usage_count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Invalid token count")
    return value


class NoGeneration(Exception):
    """Generation was not dispatched, or the platform rejected the request."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def parse(text):
    """Models without a strict JSON mode often wrap the object in prose or a code fence."""
    try:
        return json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        return json.loads(text[start:end + 1]) if 0 <= start < end else None


def estimate(text):
    """A deliberately high token estimate for platforms without a counting endpoint."""
    wide = sum(ord(c) > 127 for c in text)
    return wide * 3 // 2 + (len(text) - wide + 1) // 2 + 64


class Adapter:
    def __init__(self, key, base_url):
        self.key, self.base_url = key, base_url

    def headers(self):
        return {"Authorization": "Bearer " + self.key} if self.key else {}

    def post(self, route, body):
        req = urllib.request.Request(self.base_url + route, json.dumps(body).encode(),
                                     {"Content-Type": "application/json", **self.headers()})
        try:
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=90) as response:
                return json.loads(response.read(2_000_000))
        except urllib.error.HTTPError as error:
            if 400 <= error.code < 500:  # Rejected before any generation: key, model or request.
                raise NoGeneration from None
            raise


class OpenAI(Adapter):
    """Responses API, with an exact input count before dispatch."""
    def __init__(self, key, base_url=PLATFORMS["openai"]["base_url"]):
        super().__init__(key, base_url + "/responses")

    def __call__(self, tier, instructions, context):
        body = {"model": tier.model, "instructions": instructions, "input": context,
                "text": {"format": {"type": "json_object"}}}
        try:
            count = usage_count(self.post("/input_tokens", body)["input_tokens"])
            if count + tier.output > tier.salary:
                raise ValueError("Salary ceiling")
        except Exception:
            raise NoGeneration from None
        data = self.post("", dict(body, max_output_tokens=tier.output, store=False,
                                  service_tier="default", reasoning={"effort": "low"}))
        usage = data["usage"]
        i, o = usage_count(usage["input_tokens"]), usage_count(usage["output_tokens"])
        value = None
        if data.get("status") == "completed":
            try:
                value = json.loads("\n".join(c["text"] for item in data["output"]
                                   if item.get("type") == "message"
                                   for c in item.get("content", [])
                                   if c.get("type") == "output_text"))
            except (KeyError, TypeError, ValueError):
                pass
        return value, i, o


class Anthropic(Adapter):
    """Messages API over plain HTTP, keeping the project free of third-party packages."""
    def headers(self):
        return {"x-api-key": self.key, "anthropic-version": "2026-10-21"}

    def __call__(self, tier, instructions, context):
        body = {"model": tier.model, "system": instructions,
                "messages": [{"role": "user", "content": context}]}
        try:
            count = usage_count(self.post("/messages/count_tokens", body)["input_tokens"])
            if count + 64 + tier.output > tier.salary:
                raise ValueError("Salary ceiling")
        except Exception:
            raise NoGeneration from None
        # Thinking cannot be switched off on current models and is billed as output.
        data = self.post("/messages", dict(body, max_tokens=tier.output,
                                           output_config={"effort": "low"}))
        usage = data["usage"]
        i = sum(usage_count(usage.get(k) or 0) for k in
                ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        o = usage_count(usage["output_tokens"])
        value = None
        if data.get("stop_reason") == "end_turn":
            try:
                value = parse("\n".join(b["text"] for b in data["content"] if b.get("type") == "text"))
            except (KeyError, TypeError, ValueError):
                pass
        return value, i, o


class Chat(Adapter):
    """OpenAI-compatible Chat Completions, the format most platforms and local servers accept."""
    def __call__(self, tier, instructions, context):
        if estimate(instructions + context) + tier.output > tier.salary:
            raise NoGeneration
        data = self.post("/chat/completions", {
            "model": tier.model, "max_tokens": tier.output,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": instructions},
                         {"role": "user", "content": context}]})
        usage = data["usage"]
        i, o = usage_count(usage["prompt_tokens"]), usage_count(usage["completion_tokens"])
        value = None
        try:
            choice = data["choices"][0]
            if choice.get("finish_reason") == "stop":
                value = parse(choice["message"]["content"])
        except (KeyError, IndexError, TypeError, ValueError):
            pass
        return value, i, o


def connect(key, conn):
    return {"openai": OpenAI, "anthropic": Anthropic, "chat": Chat}[conn["api"]](key, conn["base_url"])


def catalog():
    """What the launch form shows: names, default models, list prices and their source."""
    return {k: dict(name=p["name"], pricing=p.get("pricing"), needs_url="base_url" not in p,
                    needs_model="models" not in p, free=k == "ollama",
                    models=[dict(model=m, input=i, output=o) for m, i, o in p.get("models", ())])
            for k, p in PLATFORMS.items()}
