from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx

from .errors import MemoidError
from .types import (
    AddResult,
    DailyUsage,
    EntityContext,
    ExtractResult,
    GraphEntity,
    GraphRelationship,
    Memory,
    MemoryHistory,
    Project,
    RecallResult,
    SearchResult,
    UsageStats,
    UserContext,
)

DEFAULT_BASE_URL = "https://api.memoid.dev"
MAX_PROJECT_INSTRUCTIONS = 4000


def _seg(value: str) -> str:
    return quote(str(value), safe="$&+,:;=@")


def _compact(**kwargs: Any) -> Dict[str, Any]:
    return {k: v for k, v in kwargs.items() if v is not None}


def _obj(data: Any) -> Dict[str, Any]:
    return data if isinstance(data, dict) else {}


def _found(data: Any, what: str) -> Dict[str, Any]:
    if not isinstance(data, dict):
        raise MemoidError(f"{what} not found", status_code=404)
    return data


def _items(data: Any, key: str = "results") -> List[Any]:
    if isinstance(data, dict):
        data = data.get(key)
    return data if isinstance(data, list) else []


def _batch_item(item: Dict[str, Any]) -> Dict[str, Any]:
    memory_id = item.get("memory_id") or item.get("id")
    text = item.get("text") if item.get("text") is not None else item.get("memory")
    if not memory_id or text is None:
        raise ValueError("each batch item needs an id and the new memory text")
    return _compact(memory_id=memory_id, text=text, metadata=item.get("metadata"))


def _check_instructions(custom_instructions: Optional[str]) -> None:
    if custom_instructions and len(custom_instructions.encode("utf-8")) > MAX_PROJECT_INSTRUCTIONS:
        raise ValueError("custom_instructions can be at most 4,000 characters")


def _project_body(
    name: Optional[str],
    custom_instructions: Optional[str],
    custom_categories: Optional[List[str]],
) -> Dict[str, Any]:
    _check_instructions(custom_instructions)
    return _compact(
        name=name,
        custom_instructions=custom_instructions,
        custom_categories=list(custom_categories) if custom_categories is not None else None,
    )


def _error(response: httpx.Response) -> MemoidError:
    body: Dict[str, Any] = {}
    try:
        body = _obj(response.json())
    except ValueError:
        pass
    message = body.get("message") or response.text.strip() or response.reason_phrase
    return MemoidError(str(message or "request failed"), response.status_code, body)


def _parse(response: httpx.Response) -> Any:
    if not response.is_success:
        raise _error(response)
    if not response.content:
        return None
    try:
        return response.json()
    except ValueError as exc:
        raise MemoidError("response is not valid JSON", response.status_code) from exc


def _transport_error(exc: httpx.HTTPError) -> MemoidError:
    return MemoidError(str(exc) or exc.__class__.__name__)


class MemoryClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        transport: Optional[httpx.BaseTransport] = None,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
            transport=transport,
        )

    def __enter__(self) -> "MemoryClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise _transport_error(exc) from exc
        return _parse(response)

    # Memories

    def add(
        self,
        messages: List[Dict[str, str]],
        user_id: str,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        infer: bool = True,
        extract_graph: bool = False,
        instructions: Optional[str] = None,
        update_instructions: Optional[str] = None,
    ) -> List[AddResult]:
        data = self._request("POST", "/v1/memories", json=_compact(
            messages=messages,
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
            metadata=metadata,
            infer=infer,
            extract_graph=extract_graph,
            instructions=instructions,
            update_instructions=update_instructions,
        ))
        return [AddResult.from_dict(r) for r in _items(data)]

    def get(self, memory_id: str) -> Memory:
        return Memory.from_dict(_found(self._request("GET", f"/v1/memories/{_seg(memory_id)}"), "memory"))

    def get_all(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Memory]:
        data = self._request("GET", "/v1/memories", params=_compact(
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
            limit=limit,
            offset=offset,
        ))
        return [Memory.from_dict(m) for m in _items(data)]

    def search(
        self,
        query: str,
        user_id: str,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
        limit: int = 10,
        threshold: Optional[float] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        data = self._request("POST", "/v1/search", json=_compact(
            query=query,
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
            limit=limit,
            threshold=threshold,
            filters=filters,
        ))
        return [SearchResult.from_dict(r) for r in _items(data)]

    def recall(
        self,
        query: str,
        user_id: str,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
        memory_limit: Optional[int] = None,
        threshold: Optional[float] = None,
        include_graph: bool = False,
    ) -> RecallResult:
        data = self._request("POST", "/v1/recall", json=_compact(
            query=query,
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
            memory_limit=memory_limit,
            threshold=threshold,
            include_graph=include_graph,
        ))
        return RecallResult.from_dict(_obj(data))

    def get_user_context(
        self,
        user_id: str,
        agent_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> UserContext:
        data = self._request("GET", "/v1/context", params=_compact(
            user_id=user_id,
            agent_id=agent_id,
            limit=limit,
        ))
        return UserContext.from_dict(_obj(data))

    def update(
        self,
        memory_id: str,
        memory: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Memory:
        data = self._request(
            "PUT",
            f"/v1/memories/{_seg(memory_id)}",
            json=_compact(text=memory, metadata=metadata),
        )
        return Memory.from_dict(_found(data, "memory"))

    def delete(self, memory_id: str) -> bool:
        self._request("DELETE", f"/v1/memories/{_seg(memory_id)}")
        return True

    def delete_all(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
    ) -> bool:
        self._request("DELETE", "/v1/memories", params=_compact(
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
        ))
        return True

    def history(self, memory_id: str) -> List[MemoryHistory]:
        data = self._request("GET", f"/v1/memories/{_seg(memory_id)}/history")
        return [MemoryHistory.from_dict(h) for h in _items(data)]

    def batch_update(self, memories: List[Dict[str, Any]]) -> bool:
        """Each item: {"id": ..., "memory": ..., "metadata": ...}."""
        body = {"memories": [_batch_item(m) for m in memories]}
        self._request("PUT", "/v1/batch", json=body)
        return True

    def batch_delete(self, memory_ids: List[str]) -> bool:
        body = {"memories": [{"memory_id": i} for i in memory_ids]}
        self._request("DELETE", "/v1/batch", json=body)
        return True

    def feedback(
        self,
        memory_id: str,
        feedback: str,
        feedback_reason: Optional[str] = None,
    ) -> bool:
        self._request("POST", "/v1/feedback", json=_compact(
            memory_id=memory_id,
            feedback=feedback,
            feedback_reason=feedback_reason,
        ))
        return True

    # Users

    def get_users(self) -> List[str]:
        data = self._request("GET", "/v1/entities")
        return [str(u["name"]) for u in _items(data) if isinstance(u, dict) and u.get("name")]

    def delete_user(self, user_id: str) -> bool:
        self._request("DELETE", f"/v1/entities/user/{_seg(user_id)}")
        return True

    # Projects

    def get_projects(self) -> List[Project]:
        return [Project.from_dict(p) for p in _items(self._request("GET", "/v1/projects"))]

    def get_project(self, project_id: str) -> Project:
        return Project.from_dict(_found(self._request("GET", f"/v1/projects/{_seg(project_id)}"), "project"))

    def create_project(
        self,
        name: str,
        custom_instructions: Optional[str] = None,
        custom_categories: Optional[List[str]] = None,
    ) -> Project:
        _check_instructions(custom_instructions)
        project = Project.from_dict(_obj(self._request("POST", "/v1/projects", json={"name": name})))
        if custom_instructions is None and custom_categories is None:
            return project
        return self.update_project(
            project.id,
            custom_instructions=custom_instructions,
            custom_categories=custom_categories,
        )

    def update_project(
        self,
        project_id: str,
        name: Optional[str] = None,
        custom_instructions: Optional[str] = None,
        custom_categories: Optional[List[str]] = None,
    ) -> Project:
        data = self._request(
            "PATCH",
            f"/v1/projects/{_seg(project_id)}",
            json=_project_body(name, custom_instructions, custom_categories),
        )
        return Project.from_dict(_found(data, "project"))

    def delete_project(self, project_id: str) -> bool:
        self._request("DELETE", f"/v1/projects/{_seg(project_id)}")
        return True

    # Knowledge graph

    def add_entity(
        self,
        name: str,
        entity_type: str,
        user_id: Optional[str] = None,
    ) -> GraphEntity:
        data = self._request("POST", "/v1/graph/entities", json=_compact(
            name=name,
            type=entity_type,
            user_id=user_id,
        ))
        return GraphEntity.from_dict(_obj(data))

    def get_entities(self, limit: int = 100) -> List[GraphEntity]:
        data = self._request("GET", "/v1/graph/entities", params={"limit": limit})
        return [GraphEntity.from_dict(e) for e in _items(data)]

    def get_entity(self, name: str) -> EntityContext:
        return EntityContext.from_dict(_obj(self._request("GET", f"/v1/graph/entities/{_seg(name)}")))

    def delete_entity(self, name: str) -> bool:
        self._request("DELETE", f"/v1/graph/entities/{_seg(name)}")
        return True

    def add_relationship(
        self,
        subject: str,
        predicate: str,
        object: str,
        subject_type: Optional[str] = None,
        object_type: Optional[str] = None,
        memory_id: Optional[str] = None,
    ) -> bool:
        self._request("POST", "/v1/graph/relationships", json=_compact(
            subject=subject,
            subject_type=subject_type,
            predicate=predicate,
            object=object,
            object_type=object_type,
            memory_id=memory_id,
        ))
        return True

    def get_relationships(self, limit: int = 100) -> List[GraphRelationship]:
        data = self._request("GET", "/v1/graph/relationships", params={"limit": limit})
        return [GraphRelationship.from_dict(r) for r in _items(data)]

    def delete_relationship(self, subject: str, predicate: str, object: str) -> bool:
        self._request("DELETE", "/v1/graph/relationships", params={
            "subject": subject,
            "predicate": predicate,
            "object": object,
        })
        return True

    def query_graph(self, entity: str, depth: int = 2) -> List[GraphEntity]:
        data = self._request("POST", "/v1/graph/query", json={"entity": entity, "depth": depth})
        return [GraphEntity.from_dict(e) for e in _items(data)]

    def search_graph(self, query: str, limit: int = 20) -> List[GraphEntity]:
        data = self._request("POST", "/v1/graph/search", json={"query": query, "limit": limit})
        return [GraphEntity.from_dict(e) for e in _items(data)]

    def extract_knowledge(
        self,
        text: str,
        memory_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> ExtractResult:
        data = self._request("POST", "/v1/graph/extract", json=_compact(
            text=text,
            memory_id=memory_id,
            user_id=user_id,
        ))
        return ExtractResult.from_dict(_obj(data))

    # Usage

    def get_usage_stats(self) -> UsageStats:
        return UsageStats.from_dict(_obj(self._request("GET", "/v1/usage/stats")))

    def get_usage_daily(self, days: int = 30) -> List[DailyUsage]:
        data = self._request("GET", "/v1/usage/daily", params={"days": days})
        return [DailyUsage.from_dict(d) for d in _items(data, "usage")]


class AsyncMemoryClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
            transport=transport,
        )

    async def __aenter__(self) -> "AsyncMemoryClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    async def close(self) -> None:
        await self._client.aclose()

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = await self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise _transport_error(exc) from exc
        return _parse(response)

    # Memories

    async def add(
        self,
        messages: List[Dict[str, str]],
        user_id: str,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        infer: bool = True,
        extract_graph: bool = False,
        instructions: Optional[str] = None,
        update_instructions: Optional[str] = None,
    ) -> List[AddResult]:
        data = await self._request("POST", "/v1/memories", json=_compact(
            messages=messages,
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
            metadata=metadata,
            infer=infer,
            extract_graph=extract_graph,
            instructions=instructions,
            update_instructions=update_instructions,
        ))
        return [AddResult.from_dict(r) for r in _items(data)]

    async def get(self, memory_id: str) -> Memory:
        return Memory.from_dict(_found(await self._request("GET", f"/v1/memories/{_seg(memory_id)}"), "memory"))

    async def get_all(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Memory]:
        data = await self._request("GET", "/v1/memories", params=_compact(
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
            limit=limit,
            offset=offset,
        ))
        return [Memory.from_dict(m) for m in _items(data)]

    async def search(
        self,
        query: str,
        user_id: str,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
        limit: int = 10,
        threshold: Optional[float] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        data = await self._request("POST", "/v1/search", json=_compact(
            query=query,
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
            limit=limit,
            threshold=threshold,
            filters=filters,
        ))
        return [SearchResult.from_dict(r) for r in _items(data)]

    async def recall(
        self,
        query: str,
        user_id: str,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
        memory_limit: Optional[int] = None,
        threshold: Optional[float] = None,
        include_graph: bool = False,
    ) -> RecallResult:
        data = await self._request("POST", "/v1/recall", json=_compact(
            query=query,
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
            memory_limit=memory_limit,
            threshold=threshold,
            include_graph=include_graph,
        ))
        return RecallResult.from_dict(_obj(data))

    async def get_user_context(
        self,
        user_id: str,
        agent_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> UserContext:
        data = await self._request("GET", "/v1/context", params=_compact(
            user_id=user_id,
            agent_id=agent_id,
            limit=limit,
        ))
        return UserContext.from_dict(_obj(data))

    async def update(
        self,
        memory_id: str,
        memory: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Memory:
        data = await self._request(
            "PUT",
            f"/v1/memories/{_seg(memory_id)}",
            json=_compact(text=memory, metadata=metadata),
        )
        return Memory.from_dict(_found(data, "memory"))

    async def delete(self, memory_id: str) -> bool:
        await self._request("DELETE", f"/v1/memories/{_seg(memory_id)}")
        return True

    async def delete_all(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        run_id: Optional[str] = None,
        project_id: Optional[str] = None,
    ) -> bool:
        await self._request("DELETE", "/v1/memories", params=_compact(
            user_id=user_id,
            agent_id=agent_id,
            run_id=run_id,
            project_id=project_id,
        ))
        return True

    async def history(self, memory_id: str) -> List[MemoryHistory]:
        data = await self._request("GET", f"/v1/memories/{_seg(memory_id)}/history")
        return [MemoryHistory.from_dict(h) for h in _items(data)]

    async def batch_update(self, memories: List[Dict[str, Any]]) -> bool:
        """Each item: {"id": ..., "memory": ..., "metadata": ...}."""
        body = {"memories": [_batch_item(m) for m in memories]}
        await self._request("PUT", "/v1/batch", json=body)
        return True

    async def batch_delete(self, memory_ids: List[str]) -> bool:
        body = {"memories": [{"memory_id": i} for i in memory_ids]}
        await self._request("DELETE", "/v1/batch", json=body)
        return True

    async def feedback(
        self,
        memory_id: str,
        feedback: str,
        feedback_reason: Optional[str] = None,
    ) -> bool:
        await self._request("POST", "/v1/feedback", json=_compact(
            memory_id=memory_id,
            feedback=feedback,
            feedback_reason=feedback_reason,
        ))
        return True

    # Users

    async def get_users(self) -> List[str]:
        data = await self._request("GET", "/v1/entities")
        return [str(u["name"]) for u in _items(data) if isinstance(u, dict) and u.get("name")]

    async def delete_user(self, user_id: str) -> bool:
        await self._request("DELETE", f"/v1/entities/user/{_seg(user_id)}")
        return True

    # Projects

    async def get_projects(self) -> List[Project]:
        return [Project.from_dict(p) for p in _items(await self._request("GET", "/v1/projects"))]

    async def get_project(self, project_id: str) -> Project:
        return Project.from_dict(_found(await self._request("GET", f"/v1/projects/{_seg(project_id)}"), "project"))

    async def create_project(
        self,
        name: str,
        custom_instructions: Optional[str] = None,
        custom_categories: Optional[List[str]] = None,
    ) -> Project:
        _check_instructions(custom_instructions)
        project = Project.from_dict(
            _obj(await self._request("POST", "/v1/projects", json={"name": name}))
        )
        if custom_instructions is None and custom_categories is None:
            return project
        return await self.update_project(
            project.id,
            custom_instructions=custom_instructions,
            custom_categories=custom_categories,
        )

    async def update_project(
        self,
        project_id: str,
        name: Optional[str] = None,
        custom_instructions: Optional[str] = None,
        custom_categories: Optional[List[str]] = None,
    ) -> Project:
        data = await self._request(
            "PATCH",
            f"/v1/projects/{_seg(project_id)}",
            json=_project_body(name, custom_instructions, custom_categories),
        )
        return Project.from_dict(_found(data, "project"))

    async def delete_project(self, project_id: str) -> bool:
        await self._request("DELETE", f"/v1/projects/{_seg(project_id)}")
        return True

    # Knowledge graph

    async def add_entity(
        self,
        name: str,
        entity_type: str,
        user_id: Optional[str] = None,
    ) -> GraphEntity:
        data = await self._request("POST", "/v1/graph/entities", json=_compact(
            name=name,
            type=entity_type,
            user_id=user_id,
        ))
        return GraphEntity.from_dict(_obj(data))

    async def get_entities(self, limit: int = 100) -> List[GraphEntity]:
        data = await self._request("GET", "/v1/graph/entities", params={"limit": limit})
        return [GraphEntity.from_dict(e) for e in _items(data)]

    async def get_entity(self, name: str) -> EntityContext:
        data = await self._request("GET", f"/v1/graph/entities/{_seg(name)}")
        return EntityContext.from_dict(_obj(data))

    async def delete_entity(self, name: str) -> bool:
        await self._request("DELETE", f"/v1/graph/entities/{_seg(name)}")
        return True

    async def add_relationship(
        self,
        subject: str,
        predicate: str,
        object: str,
        subject_type: Optional[str] = None,
        object_type: Optional[str] = None,
        memory_id: Optional[str] = None,
    ) -> bool:
        await self._request("POST", "/v1/graph/relationships", json=_compact(
            subject=subject,
            subject_type=subject_type,
            predicate=predicate,
            object=object,
            object_type=object_type,
            memory_id=memory_id,
        ))
        return True

    async def get_relationships(self, limit: int = 100) -> List[GraphRelationship]:
        data = await self._request("GET", "/v1/graph/relationships", params={"limit": limit})
        return [GraphRelationship.from_dict(r) for r in _items(data)]

    async def delete_relationship(self, subject: str, predicate: str, object: str) -> bool:
        await self._request("DELETE", "/v1/graph/relationships", params={
            "subject": subject,
            "predicate": predicate,
            "object": object,
        })
        return True

    async def query_graph(self, entity: str, depth: int = 2) -> List[GraphEntity]:
        data = await self._request("POST", "/v1/graph/query", json={"entity": entity, "depth": depth})
        return [GraphEntity.from_dict(e) for e in _items(data)]

    async def search_graph(self, query: str, limit: int = 20) -> List[GraphEntity]:
        data = await self._request("POST", "/v1/graph/search", json={"query": query, "limit": limit})
        return [GraphEntity.from_dict(e) for e in _items(data)]

    async def extract_knowledge(
        self,
        text: str,
        memory_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> ExtractResult:
        data = await self._request("POST", "/v1/graph/extract", json=_compact(
            text=text,
            memory_id=memory_id,
            user_id=user_id,
        ))
        return ExtractResult.from_dict(_obj(data))

    # Usage

    async def get_usage_stats(self) -> UsageStats:
        return UsageStats.from_dict(_obj(await self._request("GET", "/v1/usage/stats")))

    async def get_usage_daily(self, days: int = 30) -> List[DailyUsage]:
        data = await self._request("GET", "/v1/usage/daily", params={"days": days})
        return [DailyUsage.from_dict(d) for d in _items(data, "usage")]
