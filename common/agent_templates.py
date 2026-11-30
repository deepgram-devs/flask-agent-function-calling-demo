import json
import os
import glob
import re
from pathlib import Path
from common.agent_functions import FUNCTION_DEFINITIONS, CHECK_HOTWORD_DEFINITION, CLOSE_HOTWORD_SESSION_DEFINITION, set_hotword
from common.prompt_templates import DEEPGRAM_PROMPT_TEMPLATE, PROMPT_TEMPLATE
from datetime import datetime


# ---------------------------------------------------------------------------
# Module-level constants (preserved for backward compat — client.py imports
# AGENT_AUDIO_SAMPLE_RATE directly from this module)
# ---------------------------------------------------------------------------

VOICE = "aura-2-thalia-en"

USER_AUDIO_SAMPLE_RATE = 16000
USER_AUDIO_SECS_PER_CHUNK = 0.05
USER_AUDIO_SAMPLES_PER_CHUNK = round(USER_AUDIO_SAMPLE_RATE * USER_AUDIO_SECS_PER_CHUNK)

AGENT_AUDIO_SAMPLE_RATE = 16000
AGENT_AUDIO_BYTES_PER_SEC = 2 * AGENT_AUDIO_SAMPLE_RATE

VOICE_AGENT_URL = "wss://agent.deepgram.com/v1/agent/converse"

AUDIO_SETTINGS = {
    "input": {
        "encoding": "linear16",
        "sample_rate": USER_AUDIO_SAMPLE_RATE,
    },
    "output": {
        "encoding": "linear16",
        "sample_rate": AGENT_AUDIO_SAMPLE_RATE,
        "container": "none",
    },
}

# ---------------------------------------------------------------------------
# JSON config directory
# ---------------------------------------------------------------------------

CONFIGS_DIR = Path(__file__).parent.parent / "configs"

# A config id is the filename stem under CONFIGS_DIR. DO NOT loosen this to
# allow '/', '.' or '\\': ids arrive from anonymous requests (POST /configs,
# DELETE /configs/<id>, session start), and a path character would let them
# read, write or delete .json files outside configs/.
CONFIG_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")


# ---------------------------------------------------------------------------
# Helper — read Deepgram documentation files (kept for deepgram config compat)
# ---------------------------------------------------------------------------

def read_documentation_files(docs_dir):
    """Read all .mdx files in the specified directory and return their contents."""
    documentation = {}
    if not os.path.exists(docs_dir):
        return documentation
    mdx_files = glob.glob(os.path.join(docs_dir, "*.mdx"))
    for file_path in mdx_files:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                key = os.path.basename(file_path).replace(".mdx", "")
                documentation[key] = f.read()
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
    return documentation


# ---------------------------------------------------------------------------
# AgentTemplates — JSON config loader + instance settings builder
# ---------------------------------------------------------------------------

class AgentTemplates:
    """Loads demo configs from configs/*.json.

    Instance usage (called by VoiceAgent):
        templates = AgentTemplates(industry, voiceModel, voiceName, language)
        templates.settings          -> dict to send as WS Settings message
        templates.voice_agent_url   -> str
        templates.user_audio_sample_rate / user_audio_samples_per_chunk

    Static CRUD usage (called by Flask routes):
        AgentTemplates.load_all()       -> list[dict]
        AgentTemplates.load(id)         -> dict | None
        AgentTemplates.save(config)     -> dict
        AgentTemplates.delete(id)       -> bool
    """

    def __init__(
        self,
        industry="deepgram",
        voiceModel=None,
        voiceName="",
        language=None,
        docs_dir="deepgram-docs/fern/docs",
    ):
        # voiceModel and language default to None, meaning "use the config's".
        # Any value the caller passes wins, including aura-2-thalia-en and "en".
        self.industry = industry
        cfg = AgentTemplates.load(industry)
        config = cfg or {}
        self.voiceModel = voiceModel or config.get("voiceModel") or VOICE
        # The config's voiceName names the config's model; an overridden model
        # gets a name derived from itself.
        self.voiceName = (
            voiceName
            or (None if voiceModel else config.get("voiceName"))
            or self._voice_name_from_model(self.voiceModel)
        )
        self.language = language or config.get("language") or "en"

        self.voice_agent_url = VOICE_AGENT_URL
        self.user_audio_sample_rate = USER_AUDIO_SAMPLE_RATE
        self.user_audio_secs_per_chunk = USER_AUDIO_SECS_PER_CHUNK
        self.user_audio_samples_per_chunk = USER_AUDIO_SAMPLES_PER_CHUNK
        self.agent_audio_sample_rate = AGENT_AUDIO_SAMPLE_RATE
        self.agent_audio_bytes_per_sec = AGENT_AUDIO_BYTES_PER_SEC

        # Use the JSON config when there is one; fall back to a sensible default
        if cfg:
            system_prompt = cfg.get("systemPrompt", "")
            greeting = cfg.get("greeting", "Hello, how can I help you today?")
            voice_model = self.voiceModel
            config_language = cfg.get("language", self.language)
            # Whitespace-only means no hotword, here and in set_hotword.
            hotword = (cfg.get("hotword") or "").strip() or None
            # Substitute {{agentName}} using the caller-passed voice name/model,
            # not the config default (which would ignore the user's selection)
            agent_name = self.voiceName
            system_prompt = system_prompt.replace("{{agentName}}", agent_name)
            greeting = greeting.replace("{{agentName}}", agent_name)
        else:
            # No JSON config found — build defaults (legacy behavior for unknown ids)
            system_prompt = PROMPT_TEMPLATE.format(
                current_date=datetime.now().strftime("%A, %B %d, %Y")
            )
            greeting = "Hello, how can I help you today?"
            voice_model = self.voiceModel
            config_language = self.language
            hotword = None

            # Special case: deepgram industry still uses doc-based prompt
            if industry == "deepgram":
                doc_text = ""
                docs = read_documentation_files(docs_dir)
                if docs:
                    doc_text = "Available documentation topics: " + ", ".join(docs.keys())
                system_prompt = DEEPGRAM_PROMPT_TEMPLATE.format(documentation=doc_text)

        # Override voice model and language if explicitly passed by caller
        if voiceModel:
            voice_model = voiceModel
        if language:
            config_language = language

        # Industry-specific or hotword function definitions
        if industry == "citibank":
            from citibank.agent_functions import CITIBANK_FUNCTION_DEFINITIONS
            set_hotword(None)
            functions = CITIBANK_FUNCTION_DEFINITIONS
        else:
            # Hotword mode: register the hotword and extend system prompt + functions
            set_hotword(hotword)
            if hotword:
                system_prompt += (
                    f"\n\nHOTWORD ACTIVATION (CRITICAL RULE):\n"
                    f"You are in hotword mode. The activation hotword is \"{hotword}\".\n"
                    f"You MUST call check_hotword with the exact transcript before responding to ANYTHING the user says.\n"
                    f"- If check_hotword returns {{\"active\": false}}: Do not speak. Stay completely silent.\n"
                    f"- If check_hotword returns {{\"active\": true}}: Respond naturally to the \"query\" field.\n"
                    f"This rule applies to every single utterance, no exceptions.\n\n"
                    f"ENDING A HOTWORD CONVERSATION:\n"
                    f"When the user's request is fully resolved and they signal they are done "
                    f"(e.g. 'thanks', 'got it', 'okay', 'perfect', 'that's all', 'great'), "
                    f"call close_hotword_session, then give a brief closing remark and go silent. "
                    f"Do not keep the conversation going after the task is complete."
                )
                functions = FUNCTION_DEFINITIONS + [CHECK_HOTWORD_DEFINITION, CLOSE_HOTWORD_SESSION_DEFINITION]
            else:
                functions = FUNCTION_DEFINITIONS

        # Build listen provider (add language for non-English STT)
        listen_provider = {"type": "deepgram", "model": "nova-3"}
        if config_language != "en":
            listen_provider["language"] = config_language

        # Build speak block (ElevenLabs or Deepgram)
        el_api_key = os.environ.get("ELEVENLABS_API_KEY", "")
        tts_provider_cfg = cfg.get("ttsProvider", "deepgram") if cfg else "deepgram"
        if tts_provider_cfg == "eleven_labs" and el_api_key:
            voice_id = cfg.get("elevenLabsVoiceId", "")
            el_provider = {
                "type": "eleven_labs",
                "model_id": cfg.get("elevenLabsModel", "eleven_turbo_v2_5"),
            }
            speak_block = {
                "provider": el_provider,
                "endpoint": {
                    "url": f"wss://api.elevenlabs.io/v1/text-to-speech/{voice_id}/multi-stream-input",
                    "headers": {"xi-api-key": el_api_key},
                },
            }
        else:
            speak_block = {"provider": {"type": "deepgram", "model": voice_model}}

        self.settings = {
            "type": "Settings",
            "audio": AUDIO_SETTINGS,
            "agent": {
                "language": config_language,
                "listen": {
                    "provider": listen_provider
                },
                "think": {
                    "provider": {
                        "type": "open_ai",
                        "model": "gpt-4o-mini",
                        "temperature": 0.7,
                    },
                    "prompt": system_prompt,
                    "functions": functions,
                },
                "speak": speak_block,
                "greeting": greeting,
            },
        }

    # ------------------------------------------------------------------
    # Static CRUD methods
    # ------------------------------------------------------------------

    @staticmethod
    def load_all() -> list:
        """Return all config dicts from configs/*.json.
        Configs with 'default: true' sort first; otherwise alphabetical by id.
        Configs with 'disabled: true' are excluded.
        """
        configs = []
        for f in sorted(CONFIGS_DIR.glob("*.json")):
            with open(f) as fh:
                cfg = json.load(fh)
            if not cfg.get("disabled"):
                configs.append(cfg)
        configs.sort(key=lambda c: (0 if c.get("default") else 1, str(c.get("id", ""))))
        return configs

    @staticmethod
    def is_valid_id(config_id) -> bool:
        """True for an id that names a file directly inside CONFIGS_DIR."""
        return isinstance(config_id, str) and CONFIG_ID_PATTERN.fullmatch(config_id) is not None

    @staticmethod
    def _path(config_id: str) -> Path:
        if not AgentTemplates.is_valid_id(config_id):
            raise ValueError(f"invalid config id: {config_id!r}")
        return CONFIGS_DIR / f"{config_id}.json"

    @staticmethod
    def load(config_id: str):
        """Load a single config by id (matches filename stem). None if absent or invalid."""
        if not AgentTemplates.is_valid_id(config_id):
            return None
        path = AgentTemplates._path(config_id)
        if not path.exists():
            return None
        with open(path) as fh:
            return json.load(fh)

    @staticmethod
    def save(config: dict) -> dict:
        """Write a config dict to configs/<id>.json."""
        path = AgentTemplates._path(config["id"])
        with open(path, "w") as fh:
            json.dump(config, fh, indent=2)
        return config

    @staticmethod
    def delete(config_id: str) -> bool:
        """Delete configs/<id>.json. Returns True if deleted."""
        if not AgentTemplates.is_valid_id(config_id):
            return False
        path = AgentTemplates._path(config_id)
        if path.exists():
            path.unlink()
            return True
        return False

    # ------------------------------------------------------------------
    # Backward-compat helpers (used by VoiceAgent or external callers)
    # ------------------------------------------------------------------

    @staticmethod
    def get_system_prompt(config_id: str) -> str:
        cfg = AgentTemplates.load(config_id)
        if cfg:
            return cfg.get("systemPrompt", "")
        return ""

    @staticmethod
    def get_greeting(config_id: str) -> str:
        cfg = AgentTemplates.load(config_id)
        if cfg:
            return cfg.get("greeting", "Hello, how can I help you?")
        return "Hello, how can I help you?"

    @staticmethod
    def get_functions(config_id: str) -> list:
        cfg = AgentTemplates.load(config_id)
        if cfg:
            return cfg.get("functions", [])
        return []

    @staticmethod
    def get_available_industries():
        """Return a dict of available configs as id -> name.

        Merges any JSON configs with the legacy hardcoded list so the
        /industries route keeps working during the Phase 2 transition.
        """
        # Start with JSON-loaded configs
        result = {}
        for cfg in AgentTemplates.load_all():
            result[cfg["id"]] = cfg.get("name", cfg["id"])

        # Fall back to legacy hardcoded list if no JSON configs exist yet
        if not result:
            result = {
                "deepgram": "Deepgram",
                "healthcare": "Healthcare",
                "banking": "Banking",
                "pharmaceuticals": "Pharmaceuticals",
                "retail": "Retail",
                "travel": "Travel",
            }
        return result

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _voice_name_from_model(model: str) -> str:
        return (
            model.replace("aura-2-", "").replace("aura-", "").split("-")[0].capitalize()
        )

    # Keep old name as alias
    def get_voice_name_from_model(self, model: str) -> str:
        return self._voice_name_from_model(model)
