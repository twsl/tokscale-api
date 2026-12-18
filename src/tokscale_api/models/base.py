from pydantic import ConfigDict

MODEL_CONFIG = ConfigDict(populate_by_name=True, serialize_by_alias=True, extra="allow")
