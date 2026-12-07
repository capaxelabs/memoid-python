import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

_FRACTION = re.compile(r"\.(\d+)")


def parse_datetime(value: Any) -> Optional[datetime]:
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    text = _FRACTION.sub(lambda m: "." + (m.group(1) + "000000")[:6], text, count=1)
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


@dataclass
class Memory:
    id: str
    memory: str
    hash: Optional[str] = None
    user_id: Optional[str] = None
    agent_id: Optional[str] = None
    run_id: Optional[str] = None
    project_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    event_date: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Memory":
        return cls(
            id=data.get("id", ""),
            memory=data.get("memory", ""),
            hash=data.get("hash"),
            user_id=data.get("user_id"),
            agent_id=data.get("agent_id"),
            run_id=data.get("run_id"),
            project_id=data.get("project_id"),
            metadata=data.get("metadata"),
            event_date=data.get("event_date") or None,
            created_at=parse_datetime(data.get("created_at")),
            updated_at=parse_datetime(data.get("updated_at")),
        )


@dataclass
class AddResult:
    id: str
    memory: str
    event: str
    previous_memory: Optional[str] = None
    graph_data: Any = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AddResult":
        return cls(
            id=data.get("id", ""),
            memory=data.get("memory", ""),
            event=data.get("event", ""),
            previous_memory=data.get("previous_memory"),
            graph_data=data.get("graph_data"),
        )


@dataclass
class SearchResult:
    id: str
    memory: str
    score: float
    user_id: Optional[str] = None
    agent_id: Optional[str] = None
    run_id: Optional[str] = None
    project_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    event_date: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SearchResult":
        return cls(
            id=data.get("id", ""),
            memory=data.get("memory", ""),
            score=data.get("score") or 0.0,
            user_id=data.get("user_id"),
            agent_id=data.get("agent_id"),
            run_id=data.get("run_id"),
            project_id=data.get("project_id"),
            metadata=data.get("metadata"),
            event_date=data.get("event_date") or None,
            created_at=parse_datetime(data.get("created_at")),
            updated_at=parse_datetime(data.get("updated_at")),
        )


@dataclass
class MemoryHistory:
    id: str
    memory_id: str
    event: str
    new_memory: str = ""
    prev_memory: Optional[str] = None
    project_id: Optional[str] = None
    created_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryHistory":
        return cls(
            id=data.get("id", ""),
            memory_id=data.get("memory_id", ""),
            event=data.get("event", ""),
            new_memory=data.get("new_memory") or "",
            prev_memory=data.get("prev_memory"),
            project_id=data.get("project_id"),
            created_at=parse_datetime(data.get("created_at")),
        )


def _split_categories(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(c).strip() for c in value if str(c).strip()]
    if isinstance(value, str):
        return [c.strip() for c in value.split(",") if c.strip()]
    return []


@dataclass
class Project:
    id: str
    name: str
    org_id: Optional[str] = None
    custom_instructions: Optional[str] = None
    custom_categories: List[str] = field(default_factory=list)
    search_threshold: Optional[float] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Project":
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            org_id=data.get("org_id"),
            custom_instructions=data.get("custom_instructions") or None,
            custom_categories=_split_categories(data.get("custom_categories")),
            search_threshold=data.get("search_threshold"),
            created_at=parse_datetime(data.get("created_at")),
            updated_at=parse_datetime(data.get("updated_at")),
        )


@dataclass
class EndpointUsage:
    endpoint: str
    count: int = 0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EndpointUsage":
        return cls(endpoint=data.get("endpoint", ""), count=data.get("count") or 0)


@dataclass
class UsagePeriod:
    start: Optional[datetime] = None
    end: Optional[datetime] = None
    days: int = 0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UsagePeriod":
        return cls(
            start=parse_datetime(data.get("from")),
            end=parse_datetime(data.get("to")),
            days=data.get("days") or 0,
        )


@dataclass
class UsageLimits:
    tier: str = ""
    rate_limit_per_minute: int = 0
    max_memories: int = 0
    embedding_dimension: int = 0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UsageLimits":
        return cls(
            tier=data.get("tier") or "",
            rate_limit_per_minute=data.get("rate_limit_per_minute") or 0,
            max_memories=data.get("max_memories") or 0,
            embedding_dimension=data.get("embedding_dimension") or 0,
        )


@dataclass
class UsageStats:
    total_api_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    avg_latency_ms: float = 0.0
    total_memories: int = 0
    top_endpoints: List[EndpointUsage] = field(default_factory=list)
    period: UsagePeriod = field(default_factory=UsagePeriod)
    limits: UsageLimits = field(default_factory=UsageLimits)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UsageStats":
        stats = data.get("stats") or {}
        return cls(
            total_api_calls=stats.get("total_api_calls") or 0,
            successful_calls=stats.get("successful_calls") or 0,
            failed_calls=stats.get("failed_calls") or 0,
            avg_latency_ms=stats.get("avg_latency_ms") or 0.0,
            total_memories=stats.get("total_memories") or 0,
            top_endpoints=[EndpointUsage.from_dict(e) for e in _list(stats.get("top_endpoints"))],
            period=UsagePeriod.from_dict(data.get("period") or {}),
            limits=UsageLimits.from_dict(data.get("limits") or {}),
        )


@dataclass
class DailyUsage:
    date: str
    calls: int = 0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DailyUsage":
        return cls(date=data.get("date", ""), calls=data.get("calls") or 0)


@dataclass
class GraphEntity:
    name: str
    type: str
    uid: Optional[str] = None
    org_id: Optional[str] = None
    user_id: Optional[str] = None
    memory_ids: List[str] = field(default_factory=list)
    mention_count: Optional[int] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GraphEntity":
        return cls(
            name=data.get("name", ""),
            type=data.get("type", ""),
            uid=data.get("uid") or None,
            org_id=data.get("org_id") or None,
            user_id=data.get("user_id") or None,
            memory_ids=_list(data.get("memory_ids")),
            mention_count=data.get("mention_count"),
        )


@dataclass
class GraphRelationship:
    subject: str
    predicate: str
    object: str
    memory_id: Optional[str] = None
    strength: Optional[float] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GraphRelationship":
        return cls(
            subject=data.get("subject", ""),
            predicate=data.get("predicate", ""),
            object=data.get("object", ""),
            memory_id=data.get("memory_id") or None,
            strength=data.get("strength"),
        )


GraphRelation = GraphRelationship


def _entities(value: Any) -> List[GraphEntity]:
    return [GraphEntity.from_dict(e) for e in _list(value)]


def _relationships(value: Any) -> List[GraphRelationship]:
    return [GraphRelationship.from_dict(r) for r in _list(value)]


@dataclass
class EntityContext:
    entity: Optional[GraphEntity] = None
    relationships: List[GraphRelationship] = field(default_factory=list)
    connected: List[GraphEntity] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EntityContext":
        entity = data.get("entity")
        return cls(
            entity=GraphEntity.from_dict(entity) if entity else None,
            relationships=_relationships(data.get("relationships")),
            connected=_entities(data.get("connected")),
        )


@dataclass
class ExtractResult:
    entities: List[GraphEntity] = field(default_factory=list)
    relationships: List[GraphRelationship] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExtractResult":
        return cls(
            entities=_entities(data.get("entities")),
            relationships=_relationships(data.get("relationships")),
        )


@dataclass
class RecallResult:
    memories: List[SearchResult] = field(default_factory=list)
    entities: List[GraphEntity] = field(default_factory=list)
    relationships: List[GraphRelationship] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RecallResult":
        return cls(
            memories=[SearchResult.from_dict(m) for m in _list(data.get("memories"))],
            entities=_entities(data.get("entities")),
            relationships=_relationships(data.get("relationships")),
        )


@dataclass
class ContextStats:
    total_memories: int = 0
    total_entities: int = 0
    total_relationships: int = 0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ContextStats":
        return cls(
            total_memories=data.get("total_memories") or 0,
            total_entities=data.get("total_entities") or 0,
            total_relationships=data.get("total_relationships") or 0,
        )


@dataclass
class UserContext:
    memories: List[Memory] = field(default_factory=list)
    entities: List[GraphEntity] = field(default_factory=list)
    relationships: List[GraphRelationship] = field(default_factory=list)
    stats: ContextStats = field(default_factory=ContextStats)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UserContext":
        return cls(
            memories=[Memory.from_dict(m) for m in _list(data.get("memories"))],
            entities=_entities(data.get("entities")),
            relationships=_relationships(data.get("relationships")),
            stats=ContextStats.from_dict(data.get("stats") or {}),
        )
