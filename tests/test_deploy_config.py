"""Production settings that are easy to change by accident and costly to get wrong."""

import json
import re
from pathlib import Path

DOCKERFILE = Path(__file__).resolve().parents[1] / "Dockerfile"


def api_command():
    lines = DOCKERFILE.read_text(encoding="utf-8").splitlines()
    return json.loads(next(line for line in lines if line.startswith("CMD "))[4:])


def test_api_runs_exactly_one_worker():
    # Rate limits, the uptime cache and the inference slot are per process.
    command = api_command()
    assert command[command.index("--workers") + 1] == "1"


def test_forwarded_client_ips_are_not_trusted_from_everyone():
    command = api_command()
    assert "--forwarded-allow-ips" not in command  # set through FORWARDED_ALLOW_IPS instead

    match = re.search(r'^ENV FORWARDED_ALLOW_IPS="([^"]+)"', DOCKERFILE.read_text(), re.M)
    assert match, "the production image must set FORWARDED_ALLOW_IPS"
    assert "*" not in match.group(1)
