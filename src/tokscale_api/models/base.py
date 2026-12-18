from pydantic import AliasChoices, AliasGenerator, ConfigDict


def to_camel(name: str) -> str:
    first, *rest = name.split("_")
    return first + "".join(word[:1].upper() + word[1:] for word in rest)


MODEL_CONFIG = ConfigDict(
    populate_by_name=True,
    serialize_by_alias=True,
    extra="allow",
    alias_generator=AliasGenerator(
        validation_alias=lambda name: AliasChoices(name, to_camel(name)),
        serialization_alias=to_camel,
    ),
)
