"""Structured, schema-validated messages exchanged between agents."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

MessageType = Literal["finding", "proposal", "objection", "simulation_request", "simulation_result",
                      "decision", "approval_request", "governance_check", "error"]


class Evidence(BaseModel):
    source: str                      # tool name that produced it
    metric: str
    value: float | str
    provenance: str = "estimated_from_data"


class AgentMessage(BaseModel):
    step: int
    sender: str
    recipient: str = "Supervisor"
    type: MessageType
    content: str = Field(max_length=1200)
    evidence: list[Evidence] = Field(default_factory=list)
    levers: dict[str, float] = Field(default_factory=dict)
    confidence: float = Field(0.5, ge=0.0, le=1.0)
