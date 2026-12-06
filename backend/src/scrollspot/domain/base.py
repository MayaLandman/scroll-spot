"""Base model for everything the API returns."""

from pydantic import BaseModel, ConfigDict


class Schema(BaseModel):
    # Fields with defaults are always present in responses, so the OpenAPI schema marks
    # them required. The generated TypeScript types then need no `?? default` guards.
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)
