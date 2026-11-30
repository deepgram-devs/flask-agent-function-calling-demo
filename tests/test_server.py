"""Regression tests for the server: config ids, session lifecycle, /api/*."""

import asyncio
import json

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

    t = AgentTemplates("citibank", voiceModel="aura-2-thalia-en", language="en")
    assert t.settings["agent"]["speak"]["provider"]["model"] == "aura-2-thalia-en"


def test_no_voice_uses_the_config_voice():
    from common.agent_templates import AgentTemplates

    t = AgentTemplates("citibank")
    assert t.settings["agent"]["speak"]["provider"]["model"] == "aura-2-asteria-en"
    assert t.voiceName == "Asteria"  # derived from the config's model, not the default voice


# --- session lifecycle -------------------------------------------------------


@pytest.fixture
def no_thread(client_module, monkeypatch):
    """Start sessions without connecting to Deepgram."""
    started = []
    monkeypatch.setattr(client_module, "run_async_voice_agent", lambda: started.append(True))
    return started


def test_api_start_rejects_non_object_body(http, no_thread):
    assert http.post("/api/start-session", json=[1, 2]).status_code == 400
    assert no_thread == []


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
    assert client_module.voice_agent is not None
    sc.disconnect()
    assert client_module.voice_agent is None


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
        content = b"\x00\x00" * 100

        def raise_for_status(self):
            pass

    def fake_post(url, **kwargs):
        seen.update(kwargs["params"])
        return Resp()

    monkeypatch.setattr(client_module.requests, "post", fake_post)
    monkeypatch.setattr(client_module.asyncio, "run_coroutine_threadsafe", lambda coro, loop: coro.close())
    res = http.post("/api/speak", json={"text": "hello"})
    assert res.status_code == 200
    assert seen["container"] == "none" and seen["encoding"] == "linear16"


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
