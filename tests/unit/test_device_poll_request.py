from pydantic import TypeAdapter, ValidationError
import pytest

from tokscale_api.models.requests import DevicePollRequest


def test_device_poll_request_uses_spec_field_name() -> None:
    request = TypeAdapter(DevicePollRequest).validate_python({"deviceCode": "dc_abc123"})

    assert request.device_code == "dc_abc123"
    assert TypeAdapter(DevicePollRequest).dump_python(request, by_alias=True) == {"deviceCode": "dc_abc123"}


def test_device_poll_request_requires_device_code() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(DevicePollRequest).validate_python({})
