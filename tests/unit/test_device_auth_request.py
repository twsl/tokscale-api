from pydantic import TypeAdapter, ValidationError
import pytest

from tokscale_api.models.requests import DeviceAuthRequest


def test_device_auth_request_uses_spec_field_name_and_limit() -> None:
    request = TypeAdapter(DeviceAuthRequest).validate_python({"deviceName": "CLI on MacBook-Pro"})

    assert TypeAdapter(DeviceAuthRequest).dump_python(request, by_alias=True) == {"deviceName": "CLI on MacBook-Pro"}

    with pytest.raises(ValidationError):
        TypeAdapter(DeviceAuthRequest).validate_python({"deviceName": "x" * 121})
