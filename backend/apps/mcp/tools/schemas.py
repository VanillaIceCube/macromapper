"""Wire models for the MacroMapper MCP tools."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, JsonValue


class SettingsChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Result(BaseModel):
    data: JsonValue
    truncated: bool = False
    has_more: bool = False
    next_offset: int | None = None


class DiaryResult(Result):
    entry_date: str
    is_complete: bool


class ExecutionResult(BaseModel):
    request_id: str
    action: str
    status: Literal[
        "prepared",
        "approved",
        "cancelled",
        "expired",
        "completed",
        "in_progress",
        "uncertain",
    ]
    applied: bool | None
    replayed: bool = False
    result: Result


class FeedbackBoard(BaseModel):
    repository: str | None
    board_url: str | None


class PostedFeedback(BaseModel):
    issue_number: int
    issue_url: str
