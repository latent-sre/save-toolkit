import os
import tomllib
from pathlib import Path

DEFAULT_SETTINGS = Path(__file__).with_name("settings.toml")


def load_slots(path):
    with Path(path).open("rb") as source:
        return tomllib.load(source)["worker"]["max_in_flight"]


def configured_slots():
    return load_slots(os.environ.get("DISPATCH_CONFIG", DEFAULT_SETTINGS))
