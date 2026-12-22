"""Tool input contracts shared by prompt descriptions and runtime validation."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.domain import PatchProposal


class ToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoArguments(ToolArguments):
    pass


class FileArguments(ToolArguments):
    file: str = Field(min_length=1, max_length=500, description="One relative source filename, never a list")


class ScanArguments(ToolArguments):
    use_tree_sitter: bool = True


class TestArguments(ToolArguments):
    version: Literal["2.7", "3"] = "3"
    test_files: list[str] | None = Field(default=None, max_length=50)


class TransformArguments(ToolArguments):
    source: str = Field(max_length=524288)
    file: str | None = Field(default=None, max_length=500)


class PatchArguments(ToolArguments):
    proposal: PatchProposal
    allowed_files: list[str] = Field(max_length=100)


TOOL_ARGUMENTS = {
    "scan_repository": ScanArguments,
    "read_source_file": FileArguments,
    "parse_with_tree_sitter": FileArguments,
    "run_static_analysis": NoArguments,
    "run_unit_tests": TestArguments,
    "deterministic_migration": TransformArguments,
    "apply_patch": PatchArguments,
}


class ToolArgumentsError(ValueError):
    pass


def validate_tool_arguments(name, arguments):
    from pydantic import ValidationError

    schema = TOOL_ARGUMENTS[name]
    try:
        return schema.model_validate(arguments).model_dump()
    except ValidationError:
        raise ToolArgumentsError(
            f"Invalid arguments for {name}; accepted fields: {', '.join(schema.model_fields) or 'none'}. "
            "Consult the tool JSON schema and correct the request."
        ) from None


def tool_catalog(names):
    return [
        {"name": name, "arguments_schema": TOOL_ARGUMENTS[name].model_json_schema()} for name in sorted(names)
    ]
