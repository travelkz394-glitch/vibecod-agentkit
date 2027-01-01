"""Provider adapter interface and capability discovery.

No account scraping and no live provider calls are performed here. Integrations
must be added only for authorized user APIs and must mark unknown values as
unknown; test fixtures are explicitly labelled synthetic.
"""

CAPABILITIES = [
    {"id": "manual", "name": "Manual observation", "official_api": False, "scraping": False,
     "supports": ["quota_snapshot"], "status": "available",
     "fields": ["used", "capacity", "source", "observed_at", "reset_at"]},
    {"id": "openai", "name": "OpenAI / ChatGPT", "official_api": True, "scraping": False,
     "supports": ["usage_if_authorized_api", "subscription_limit_unknown"],
     "status": "interface_only",
     "note": "Subscription allowance API not assumed; official user API only when configured."},
    {"id": "deepseek", "name": "DeepSeek API", "official_api": True, "scraping": False,
     "supports": ["balance_api", "per_call_usage"], "status": "interface_only",
     "note": "Requires user-owned API key stored server-side; balance and response usage only."},
    {"id": "openrouter", "name": "OpenRouter", "official_api": True, "scraping": False,
     "supports": ["credits_api", "per_call_usage"], "status": "interface_only"},
    {"id": "modelscope", "name": "ModelScope", "official_api": True, "scraping": False,
     "supports": ["per_call_usage"], "status": "interface_only",
     "note": "Daily Magicubes/limit is not asserted without verified source."},
    {"id": "grok", "name": "Grok / xAI", "official_api": True, "scraping": False,
     "supports": ["subscription_unknown", "api_usage_if_authorized"], "status": "interface_only",
     "note": "Subscription and xAI API quota must remain separate."},
    {"id": "gemini", "name": "Gemini / Antigravity", "official_api": True, "scraping": False,
     "supports": ["quota_unknown"], "status": "interface_only"},
]

class ProviderAdapter:
    provider = "base"
    official = False
    synthetic = False

    def capabilities(self):
        return next((dict(c) for c in CAPABILITIES if c["id"] == self.provider), None)

    def observe(self, agent_id, payload):
        raise NotImplementedError("Live provider adapter is not configured")

class FixtureProviderAdapter(ProviderAdapter):
    """Test-only adapter. Never label fixture output as live data."""
    provider = "manual"
    official = False
    synthetic = True

    def __init__(self, payload):
        self.payload = payload

    def observe(self, agent_id, payload=None):
        data = payload or self.payload
        return {
            "agent_id": agent_id,
            "window": data.get("window", "daily"),
            "used": data.get("used", 0),
            "capacity": data.get("capacity", 1),
            "source": "fixture:synthetic",
            "observed_at": data.get("observed_at", "2026-12-31T12:00:00+00:00"),
            "reset_at": data.get("reset_at"),
            "synthetic": True,
        }
