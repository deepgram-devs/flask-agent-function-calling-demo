"""Test setup: import client.py without audio hardware or a real Deepgram key.

PyAudio needs PortAudio, which CI and the test container do not have; the
server never opens a device when browser_audio is on, so a stub module is
enough to import it.
"""

import os
import shutil
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DEEPGRAM_API_KEY", "test-key")

if "pyaudio" not in sys.modules:
    stub = types.ModuleType("pyaudio")
    stub.paInt16 = 8
    stub.paContinue = 0
    stub.PyAudio = object
    sys.modules["pyaudio"] = stub


@pytest.fixture
def configs_dir(tmp_path, monkeypatch):
    """A writable copy of configs/ so save and delete tests never touch the repo."""
    import common.agent_templates as templates

    target = tmp_path / "configs"
    shutil.copytree(ROOT / "configs", target)
    monkeypatch.setattr(templates, "CONFIGS_DIR", target)
    return target


@pytest.fixture
def client_module(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # citibank mock data writes mock_data_outputs/ here
    import client

    monkeypatch.setattr(client, "voice_agent", None)
    monkeypatch.setattr(client, "voice_agent_thread", None)
    return client


@pytest.fixture
def http(client_module):
    return client_module.app.test_client()
