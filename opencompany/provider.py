"""OpenAI Responses adapter. Pure text: no tools, endpoint overrides or retries."""
from dataclasses import dataclass
import json
import urllib.request


@dataclass(frozen=True)
class Tier:
    model: str
    input_rate: int  # hundredths of a microdollar per token
    output_rate: int
    salary: int  # total input + output ceiling per task
    output: int


# Standard USD rates, source: https://developers.openai.com/api/docs/pricing
TIERS = {
    "standard": Tier("gpt-5.4-mini", 75, 450, 14000, 3000),
    "senior": Tier("gpt-5.4", 250, 1500, 20000, 5000),
}


def cost(tier, inputs, outputs):
    return (tier.input_rate * inputs + tier.output_rate * outputs + 99) // 100


def usage_count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Invalid token count")
    return value


class NoGeneration(Exception):
    """Generation was not dispatched."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class OpenAI:
    def __init__(self, key):
        self.key = key

    def post(self, route, body):
        req = urllib.request.Request("https://api.openai.com/v1/responses" + route,
                                     json.dumps(body).encode(), {
            "Authorization": "Bearer " + self.key, "Content-Type": "application/json"})
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=90) as response:
            return json.loads(response.read(2_000_000))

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
