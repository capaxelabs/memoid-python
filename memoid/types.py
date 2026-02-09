from dataclasses import dataclass
from typing import Optional, Dict, Any
from datetime import datetime


@dataclass
class Memory:
    id: str
    memory: str
    user_id: Optional[str] = None
    agent_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Memory":
        return cls(
            id=data.get("id", ""),
            memory=data.get("memory", ""),
            user_id=data.get("user_id"),
            agent_id=data.get("agent_id"),
            metadata=data.get("metadata"),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else None,
            updated_at=datetime.fromisoformat(data["updated_at"]) if data.get("updated_at") else None,
        )


@dataclass
class SearchResult:
    id: str
    memory: str
    score: float
    user_id: Optional[str] = None
    agent_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SearchResult":
        return cls(
            id=data.get("id", ""),
            memory=data.get("memory", ""),
            score=data.get("score", 0.0),
            user_id=data.get("user_id"),
            agent_id=data.get("agent_id"),
            metadata=data.get("metadata"),
        )


@dataclass
class GraphEntity:
    id: str
    name: str
    type: str
    metadata: Optional[Dict[str, Any]] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GraphEntity":
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            type=data.get("type", ""),
            metadata=data.get("metadata"),
        )


@dataclass
class GraphRelation:
    source: str
    target: str
    relation: str
    metadata: Optional[Dict[str, Any]] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GraphRelation":
        return cls(
            source=data.get("source", ""),
            target=data.get("target", ""),
            relation=data.get("relation", ""),
            metadata=data.get("metadata"),
        )
