"""``contracts/openapi.yaml`` must be valid and describe every route of the app."""

import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
validator = pytest.importorskip("openapi_spec_validator")

SPEC_PATH = Path(__file__).resolve().parents[3] / "contracts" / "openapi.yaml"


@pytest.fixture(scope="module")
def spec():
    return yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))


def test_the_contract_is_valid_openapi(spec):
    validator.validate(spec)


def test_every_route_is_documented_and_nothing_extra_is(app, spec):
    implemented = set()
    for rule in app.url_map.iter_rules():
        if rule.endpoint == "static" or rule.rule.startswith("/media"):
            continue
        path = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", rule.rule)
        implemented.update((method.lower(), path) for method in rule.methods - {"HEAD", "OPTIONS"})
    documented = {(method, path) for path, ops in spec["paths"].items() for method in ops}
    assert implemented == documented
