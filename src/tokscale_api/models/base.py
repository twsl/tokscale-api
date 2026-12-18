from pydantic import ConfigDict


def to_camel(name: str) -> str:
    first, *rest = name.split("_")
    return first + "".join(word[:1].upper() + word[1:] for word in rest)


MODEL_CONFIG = ConfigDict(
    populate_by_name=True,
    serialize_by_alias=True,
    extra="allow",
    alias_generator=to_camel,
)
