import inspect

from pydantic import TypeAdapter, ValidationError
import pytest

from tokscale_api.models.requests import DeviceAuthRequest


def test_device_auth_request_uses_spec_field_name_and_limit() -> None:
    request = TypeAdapter(DeviceAuthRequest).validate_python({"deviceName": "CLI on MacBook-Pro"})

    assert TypeAdapter(DeviceAuthRequest).dump_python(request, by_alias=True) == {"deviceName": "CLI on MacBook-Pro"}

    with pytest.raises(ValidationError):
        TypeAdapter(DeviceAuthRequest).validate_python({"deviceName": "x" * 121})


def test_device_auth_request_accepts_device_name_at_max_length() -> None:
    request = TypeAdapter(DeviceAuthRequest).validate_python({"deviceName": "x" * 120})

    assert len(request.device_name) == 120


def test_device_auth_request_requires_device_name() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(DeviceAuthRequest).validate_python({})


def test_device_auth_request_keeps_snake_case_signature() -> None:
    assert "device_name" in str(inspect.signature(DeviceAuthRequest))


def test_device_auth_request_accepts_snake_case() -> None:
    request = TypeAdapter(DeviceAuthRequest).validate_python({"device_name": "CLI"})

    assert request.device_name == "CLI"
