"""Regression tests for the server: config ids, session lifecycle, /api/*."""

import asyncio
import json
import threading
import types

import pytest


# --- config ids --------------------------------------------------------------


@pytest.mark.parametrize("bad_id", ["../client", "/etc/passwd", "a/b", "a.b", "", 7, None, "x" * 65])
def test_invalid_config_ids_are_refused(configs_dir, bad_id):
    from common.agent_templates import AgentTemplates

    assert not AgentTemplates.is_valid_id(bad_id)
    assert AgentTemplates.load(bad_id) is None
    assert AgentTemplates.delete(bad_id) is False
    with pytest.raises(ValueError):
        AgentTemplates.save({"id": bad_id, "name": "x"})


def test_post_config_with_path_id_writes_nothing_outside_configs(http, configs_dir, tmp_path):
    res = http.post("/configs", json={"id": "../escaped", "name": "x"})
    assert res.status_code == 400
    assert not (tmp_path / "escaped.json").exists()
    assert not (configs_dir.parent / "escaped.json").exists()


def test_post_config_non_object_body_is_400(http, configs_dir):
    assert http.post("/configs", json=["id"]).status_code == 400
    assert http.post("/configs", data="nope", content_type="application/json").status_code == 400


def test_post_without_a_model_keeps_the_voice_name(http, configs_dir):
    assert http.post("/configs", json={"id": "citibank", "greeting": "Hi"}).status_code == 201
    after = json.loads((configs_dir / "citibank.json").read_text())
    assert after["voiceName"] == "Asteria" and after["greeting"] == "Hi"


def test_post_with_a_new_model_drops_the_old_voice_name(http, configs_dir):
    http.post("/configs", json={"id": "citibank", "voiceModel": "aura-2-thalia-en"})
    after = json.loads((configs_dir / "citibank.json").read_text())
    assert "voiceName" not in after


def test_edit_keeps_fields_the_builder_form_does_not_carry(http, configs_dir):
    before = json.loads((configs_dir / "bpo-tagalog.json").read_text())
    form = {"id": "bpo-tagalog", "name": "Renamed", "voiceModel": before["voiceModel"], "language": "tl"}
    assert http.post("/configs", json=form).status_code == 201
    after = json.loads((configs_dir / "bpo-tagalog.json").read_text())
    assert after["name"] == "Renamed"
    for key in ("ttsProvider", "elevenLabsVoiceId", "elevenLabsVoiceName", "elevenLabsModel", "functions"):
        assert after[key] == before[key], key


def test_all_existing_config_ids_stay_valid():
    from common.agent_templates import AgentTemplates

    ids = [c["id"] for c in AgentTemplates.load_all()]
    assert ids and all(AgentTemplates.is_valid_id(i) for i in ids)


def test_load_all_sorts_mixed_id_types(configs_dir):
    from common.agent_templates import AgentTemplates

    (configs_dir / "numeric.json").write_text(json.dumps({"id": 5, "name": "n"}))
    assert any(c["id"] == 5 for c in AgentTemplates.load_all())


# --- voice / language override -----------------------------------------------


def test_explicit_default_voice_overrides_the_config_voice():
    from common.agent_templates import AgentTemplates

    t = AgentTemplates("citibank", voiceModel="aura-2-thalia-en")
    assert t.settings["agent"]["speak"]["provider"]["model"] == "aura-2-thalia-en"
    assert t.voiceName == "Thalia"  # named after the overriding model, not the config's Asteria


def test_explicit_english_overrides_a_non_english_config():
    from common.agent_templates import AgentTemplates

    assert AgentTemplates("bpo-tagalog").language == "tl"
    t = AgentTemplates("bpo-tagalog", language="en")
    assert t.settings["agent"]["language"] == "en"
    assert "language" not in t.settings["agent"]["listen"]["provider"]


def test_configured_name_without_a_configured_model_is_kept(configs_dir):
    from common.agent_templates import AgentTemplates

    (configs_dir / "name-only.json").write_text(
        json.dumps({"id": "name-only", "systemPrompt": "I am {{agentName}}", "voiceName": "Penny"})
    )
    t = AgentTemplates("name-only")
    assert t.voiceName == "Penny" and t.settings["agent"]["think"]["prompt"] == "I am Penny"


def test_empty_config_language_sends_english(configs_dir):
    from common.agent_templates import AgentTemplates

    (configs_dir / "no-lang.json").write_text(json.dumps({"id": "no-lang", "systemPrompt": "p", "language": ""}))
    t = AgentTemplates("no-lang")
    assert t.language == "en" and t.settings["agent"]["language"] == "en"
    assert "language" not in t.settings["agent"]["listen"]["provider"]


@pytest.mark.parametrize("hotword", [True, 5, ["hey"]])
def test_non_string_hotword_in_a_config_is_no_hotword(configs_dir, hotword):
    from common.agent_templates import AgentTemplates

    (configs_dir / "odd-hotword.json").write_text(json.dumps({"id": "odd-hotword", "systemPrompt": "p", "hotword": hotword}))
    t = AgentTemplates("odd-hotword")
    assert "HOTWORD" not in t.settings["agent"]["think"]["prompt"]


def test_whitespace_hotword_in_a_config_adds_no_hotword_prompt(configs_dir):
    from common.agent_templates import AgentTemplates

    (configs_dir / "blank-hotword.json").write_text(json.dumps({"id": "blank-hotword", "systemPrompt": "p", "hotword": "   "}))
    t = AgentTemplates("blank-hotword")
    assert "HOTWORD" not in t.settings["agent"]["think"]["prompt"]
    names = [f["name"] for f in t.settings["agent"]["think"]["functions"]]
    assert "check_hotword" not in names


def test_no_voice_uses_the_config_voice():
    from common.agent_templates import AgentTemplates

    t = AgentTemplates("citibank")
    assert t.settings["agent"]["speak"]["provider"]["model"] == "aura-2-asteria-en"
    assert t.voiceName == "Asteria"  # derived from the config's model, not the default voice


# --- session lifecycle -------------------------------------------------------


@pytest.fixture
def no_thread(client_module, monkeypatch):
    """Start sessions without connecting to Deepgram.

    The worker thread is replaced by one that runs its target synchronously on
    start(), so the stub has run before the start handler returns.
    """
    started = []

    class SyncThread:
        def __init__(self, target, args=(), daemon=None):
            self._target, self._args = target, args

        def start(self):
            self._target(*self._args)

        def is_alive(self):
            return False

    monkeypatch.setattr(client_module, "threading", types.SimpleNamespace(Thread=SyncThread, Event=threading.Event))
    monkeypatch.setattr(client_module, "run_async_voice_agent", lambda agent: started.append(agent))
    return started


def test_api_start_rejects_non_object_body(http, no_thread):
    assert http.post("/api/start-session", json=[1, 2]).status_code == 400
    assert no_thread == []


def test_api_start_rejects_malformed_json(http, no_thread):
    res = http.post("/api/start-session", data="{not json", content_type="application/json")
    assert res.status_code == 400 and no_thread == []


def test_api_start_rejects_non_string_fields(http, no_thread):
    assert http.post("/api/start-session", json={"voiceName": 7}).status_code == 400
    assert no_thread == []


def test_api_start_with_a_model_override_names_the_voice_after_it(http, client_module, no_thread):
    res = http.post("/api/start-session", json={"config_id": "dubai-real-estate", "voiceModel": "aura-2-thalia-en"})
    assert res.get_json()["voiceModel"] == "aura-2-thalia-en"
    assert client_module.voice_agent.agent_templates.voiceName == "Thalia"


def test_api_start_rejects_a_falsy_config_id(http, no_thread):
    assert http.post("/api/start-session", json={"config_id": False}).status_code == 400
    assert http.post("/api/start-session", json={"config_id": ""}).status_code == 400
    assert http.post("/api/start-session", json={"config_id": None}).status_code == 400
    assert no_thread == []


def test_api_start_with_a_blank_legacy_industry_uses_the_default(http, client_module, no_thread):
    assert http.post("/api/start-session", json={"industry": ""}).get_json()["status"] == "started"
    assert client_module.voice_agent.agent_templates.industry == "deepgram"


def test_api_start_validates_before_the_already_running_check(http, no_thread):
    assert http.post("/api/start-session", json={}).get_json()["status"] == "started"
    assert http.post("/api/start-session", json={"voiceName": 7}).status_code == 400


def test_api_start_with_the_configured_model_keeps_the_configured_name(http, client_module, configs_dir, no_thread):
    (configs_dir / "custom-name.json").write_text(
        json.dumps({"id": "custom-name", "systemPrompt": "p", "voiceModel": "aura-2-pandora-en", "voiceName": "Penny"})
    )
    http.post("/api/start-session", json={"config_id": "custom-name", "voiceModel": "aura-2-pandora-en"})
    assert client_module.voice_agent.agent_templates.voiceName == "Penny"


def test_api_start_rejects_path_config_id(http, no_thread):
    assert http.post("/api/start-session", json={"config_id": "../x"}).status_code == 400
    assert no_thread == []


def test_finished_session_does_not_block_a_new_start(http, client_module, no_thread):
    assert http.post("/api/start-session", json={"config_id": "deepgram"}).get_json()["status"] == "started"
    assert http.post("/api/start-session", json={}).get_json()["status"] == "already_running"
    client_module.voice_agent.finished = True  # upstream closed, Stop never clicked
    assert http.post("/api/start-session", json={}).get_json()["status"] == "started"


def test_owner_disconnect_stops_the_session(client_module, no_thread):
    sc = client_module.socketio.test_client(client_module.app)
    sc.emit("start_voice_agent", {"config_id": "deepgram", "browserAudio": True})
    agent = client_module.voice_agent
    assert agent is not None and no_thread == [agent]
    sc.disconnect()
    assert client_module.voice_agent is None
    assert agent.stop_requested and not agent.is_running


def test_other_visitor_disconnect_leaves_the_session(client_module, no_thread):
    owner = client_module.socketio.test_client(client_module.app)
    other = client_module.socketio.test_client(client_module.app)
    owner.emit("start_voice_agent", {"config_id": "deepgram", "browserAudio": True})
    other.disconnect()
    assert client_module.voice_agent is not None
    owner.disconnect()


def test_run_ends_when_upstream_closes(client_module):
    """Deepgram closing the socket must end run(), not leave the sender waiting."""

    class ClosedUpstream:
        closed = False

        def __aiter__(self):
            return self

        async def __anext__(self):
            raise StopAsyncIteration

        async def send(self, _data):
            pass

        async def close(self):
            self.closed = True

    agent = client_module.VoiceAgent(industry="deepgram", browser_audio=True)

    async def fake_setup():
        agent.ws = ClosedUpstream()
        return True

    agent.setup = fake_setup
    loop = asyncio.new_event_loop()
    try:
        agent.set_loop(loop)
        loop.run_until_complete(asyncio.wait_for(agent.run(), timeout=5))
    finally:
        loop.close()
    assert agent.finished and not agent.is_running and agent.ws.closed


class _OpenSocket:
    """An upstream that stays open and silent, like a live agent socket."""

    closed = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        await asyncio.Event().wait()  # never yields a message

    async def send(self, _data):
        pass

    async def close(self):
        self.closed = True


def test_stop_during_setup_ends_the_session(client_module, monkeypatch):
    """Stop while the socket is still opening must not be overwritten by run()."""
    agent = client_module.VoiceAgent(industry="deepgram", browser_audio=True)
    monkeypatch.setattr(client_module, "voice_agent", agent)

    async def slow_setup():
        agent.ws = _OpenSocket()
        client_module._stop_session()  # the user clicks Stop mid-connect
        return True

    agent.setup = slow_setup
    asyncio.run(asyncio.wait_for(agent.run(), timeout=2))
    assert agent.finished and not agent.is_running and agent.ws.closed


def test_stop_before_the_worker_reaches_run_never_connects(client_module):
    agent = client_module.VoiceAgent(industry="deepgram", browser_audio=True)
    agent.stop_requested = True

    async def must_not_connect():
        raise AssertionError("setup ran after Stop")

    agent.setup = must_not_connect
    asyncio.run(agent.run())
    assert agent.finished and agent.ws is None


def test_finished_is_set_when_closing_the_socket_fails(client_module):
    agent = client_module.VoiceAgent(industry="deepgram", browser_audio=True)

    class BrokenClose(_OpenSocket):
        async def close(self):
            raise RuntimeError("close failed")

    async def half_setup():
        agent.ws = BrokenClose()
        return False

    agent.setup = half_setup
    with pytest.raises(RuntimeError):
        asyncio.run(agent.run())
    assert agent.finished


def test_setup_that_opened_the_socket_then_failed_closes_it(client_module):
    agent = client_module.VoiceAgent(industry="deepgram", browser_audio=True)

    async def half_setup():
        agent.ws = _OpenSocket()
        return False

    agent.setup = half_setup
    asyncio.run(agent.run())
    assert agent.finished and agent.ws.closed


def test_worker_that_fails_before_run_still_frees_the_slot(client_module, monkeypatch):
    agent = client_module.VoiceAgent(industry="deepgram", browser_audio=True)

    def broken_set_loop(_loop):
        raise RuntimeError("loop bootstrap failed")

    agent.set_loop = broken_set_loop
    client_module.run_async_voice_agent(agent)
    assert agent.finished


def test_stop_for_a_replaced_agent_leaves_the_new_one(client_module, monkeypatch):
    old = client_module.VoiceAgent(industry="deepgram", browser_audio=True)
    new = client_module.VoiceAgent(industry="deepgram", browser_audio=True)
    monkeypatch.setattr(client_module, "voice_agent", new)
    assert client_module._stop_session(expected=old) is False
    assert client_module.voice_agent is new and not new.stop_requested


def test_failed_setup_marks_the_session_finished(client_module):
    agent = client_module.VoiceAgent(industry="deepgram", browser_audio=True)

    async def failing_setup():
        return False

    agent.setup = failing_setup
    asyncio.run(agent.run())
    assert agent.finished


def test_audio_rate_given_as_string_is_used(client_module, monkeypatch):
    calls = []

    def fake_ratecv(data, width, channels, in_rate, out_rate, state):
        calls.append(in_rate)
        return data, ("state",)

    monkeypatch.setattr(client_module.audioop, "ratecv", fake_ratecv)
    agent = client_module.VoiceAgent(industry="deepgram", browser_audio=True)
    agent.is_running = True
    monkeypatch.setattr(client_module, "voice_agent", agent)
    client_module.handle_audio_data({"audio": b"\x00\x01" * 10, "sampleRate": "48000"})
    assert calls == [48000]
    assert agent.ratecv_state == ("state",)
    client_module.handle_audio_data({"audio": b"\x00\x01" * 10, "sampleRate": "Infinity"})
    assert calls == [48000, 44100]


# --- /api/speak and /api/conversation -----------------------------------------


class _LiveAgent:
    def __init__(self, loop):
        self.is_running = True
        self.loop = loop
        self.mic_audio_queue = asyncio.Queue()
        self.conversation_history = [{"role": "user", "content": "hi"}]


@pytest.fixture
def live_agent(client_module, monkeypatch):
    loop = asyncio.new_event_loop()
    agent = _LiveAgent(loop)
    monkeypatch.setattr(client_module, "voice_agent", agent)
    yield agent
    loop.close()


def test_speak_requests_raw_pcm(http, client_module, live_agent, monkeypatch):
    seen = {}

    class Resp:
        content = bytes(range(1, 201))  # distinct nonzero samples, unlike the silence tail

        def raise_for_status(self):
            pass

    def fake_post(url, **kwargs):
        seen.update(kwargs["params"])
        return Resp()

    queued = []

    class RecordingQueue:
        async def put(self, chunk):
            queued.append(chunk)

    live_agent.mic_audio_queue = RecordingQueue()
    monkeypatch.setattr(client_module.requests, "post", fake_post)
    monkeypatch.setattr(client_module.asyncio, "run_coroutine_threadsafe", lambda coro, loop: asyncio.run(coro))
    res = http.post("/api/speak", json={"text": "hello"})
    assert res.status_code == 200
    assert seen["container"] == "none" and seen["encoding"] == "linear16"
    injected = b"".join(queued)
    assert injected.startswith(Resp.content)  # the TTS bytes go in as-is, no header stripped or added
    assert injected[len(Resp.content):] == b"\x00" * (16000 * 2 * 800 // 1000)


@pytest.mark.parametrize("body", [None, [], {"text": ""}, {"text": "   "}, {"text": 5}])
def test_speak_rejects_bad_bodies(http, live_agent, body):
    res = http.post("/api/speak", json=body) if body is not None else http.post("/api/speak")
    assert res.status_code == 400


def test_speak_caps_text_length(http, client_module, live_agent, monkeypatch):
    monkeypatch.setattr(client_module.requests, "post", lambda *a, **k: pytest.fail("TTS called"))
    res = http.post("/api/speak", json={"text": "a" * (client_module.MAX_SPEAK_CHARS + 1)})
    assert res.status_code == 400


def test_conversation_since_must_be_an_integer(http, live_agent):
    assert http.get("/api/conversation?since=abc").status_code == 400
    assert http.get("/api/conversation?since=0").get_json() == [{"role": "user", "content": "hi"}]
    assert http.get("/api/conversation?since=-3").get_json() == [{"role": "user", "content": "hi"}]
