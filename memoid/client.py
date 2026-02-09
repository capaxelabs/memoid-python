import httpx
from typing import List, Optional, Dict, Any
from .types import Memory, SearchResult, GraphEntity, GraphRelation


class MemoryClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.memoid.dev",
        timeout: float = 30.0,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        self._client.close()

    def add(
        self,
        messages: List[Dict[str, str]],
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Memory]:
        payload: Dict[str, Any] = {"messages": messages}
        if user_id:
            payload["user_id"] = user_id
        if agent_id:
            payload["agent_id"] = agent_id
        if metadata:
            payload["metadata"] = metadata

        response = self._client.post("/v1/memories", json=payload)
        response.raise_for_status()
        data = response.json()
        return [Memory.from_dict(m) for m in data.get("memories", [])]

    def get(self, memory_id: str) -> Memory:
        response = self._client.get(f"/v1/memories/{memory_id}")
        response.raise_for_status()
        return Memory.from_dict(response.json())

    def get_all(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Memory]:
        params: Dict[str, Any] = {"limit": limit, "offset": offset}
        if user_id:
            params["user_id"] = user_id
        if agent_id:
            params["agent_id"] = agent_id

        response = self._client.get("/v1/memories", params=params)
        response.raise_for_status()
        data = response.json()
        return [Memory.from_dict(m) for m in data.get("memories", [])]

    def search(
        self,
        query: str,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        limit: int = 10,
    ) -> List[SearchResult]:
        payload: Dict[str, Any] = {"query": query, "limit": limit}
        if user_id:
            payload["user_id"] = user_id
        if agent_id:
            payload["agent_id"] = agent_id

        response = self._client.post("/v1/search", json=payload)
        response.raise_for_status()
        data = response.json()
        return [SearchResult.from_dict(r) for r in data.get("results", [])]

    def update(
        self,
        memory_id: str,
        memory: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Memory:
        payload: Dict[str, Any] = {"memory": memory}
        if metadata:
            payload["metadata"] = metadata

        response = self._client.put(f"/v1/memories/{memory_id}", json=payload)
        response.raise_for_status()
        return Memory.from_dict(response.json())

    def delete(self, memory_id: str) -> bool:
        response = self._client.delete(f"/v1/memories/{memory_id}")
        response.raise_for_status()
        return True

    def delete_all(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> bool:
        params: Dict[str, Any] = {}
        if user_id:
            params["user_id"] = user_id
        if agent_id:
            params["agent_id"] = agent_id

        response = self._client.delete("/v1/memories", params=params)
        response.raise_for_status()
        return True

    def get_graph(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        if user_id:
            params["user_id"] = user_id
        if agent_id:
            params["agent_id"] = agent_id

        response = self._client.get("/v1/graph", params=params)
        response.raise_for_status()
        data = response.json()
        return {
            "entities": [GraphEntity.from_dict(e) for e in data.get("entities", [])],
            "relations": [GraphRelation.from_dict(r) for r in data.get("relations", [])],
        }


class AsyncMemoryClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.memoid.dev",
        timeout: float = 30.0,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.close()

    async def close(self):
        await self._client.aclose()

    async def add(
        self,
        messages: List[Dict[str, str]],
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Memory]:
        payload: Dict[str, Any] = {"messages": messages}
        if user_id:
            payload["user_id"] = user_id
        if agent_id:
            payload["agent_id"] = agent_id
        if metadata:
            payload["metadata"] = metadata

        response = await self._client.post("/v1/memories", json=payload)
        response.raise_for_status()
        data = response.json()
        return [Memory.from_dict(m) for m in data.get("memories", [])]

    async def get(self, memory_id: str) -> Memory:
        response = await self._client.get(f"/v1/memories/{memory_id}")
        response.raise_for_status()
        return Memory.from_dict(response.json())

    async def get_all(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Memory]:
        params: Dict[str, Any] = {"limit": limit, "offset": offset}
        if user_id:
            params["user_id"] = user_id
        if agent_id:
            params["agent_id"] = agent_id

        response = await self._client.get("/v1/memories", params=params)
        response.raise_for_status()
        data = response.json()
        return [Memory.from_dict(m) for m in data.get("memories", [])]

    async def search(
        self,
        query: str,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        limit: int = 10,
    ) -> List[SearchResult]:
        payload: Dict[str, Any] = {"query": query, "limit": limit}
        if user_id:
            payload["user_id"] = user_id
        if agent_id:
            payload["agent_id"] = agent_id

        response = await self._client.post("/v1/search", json=payload)
        response.raise_for_status()
        data = response.json()
        return [SearchResult.from_dict(r) for r in data.get("results", [])]

    async def update(
        self,
        memory_id: str,
        memory: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Memory:
        payload: Dict[str, Any] = {"memory": memory}
        if metadata:
            payload["metadata"] = metadata

        response = await self._client.put(f"/v1/memories/{memory_id}", json=payload)
        response.raise_for_status()
        return Memory.from_dict(response.json())

    async def delete(self, memory_id: str) -> bool:
        response = await self._client.delete(f"/v1/memories/{memory_id}")
        response.raise_for_status()
        return True

    async def delete_all(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> bool:
        params: Dict[str, Any] = {}
        if user_id:
            params["user_id"] = user_id
        if agent_id:
            params["agent_id"] = agent_id

        response = await self._client.delete("/v1/memories", params=params)
        response.raise_for_status()
        return True

    async def get_graph(
        self,
        user_id: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        if user_id:
            params["user_id"] = user_id
        if agent_id:
            params["agent_id"] = agent_id

        response = await self._client.get("/v1/graph", params=params)
        response.raise_for_status()
        data = response.json()
        return {
            "entities": [GraphEntity.from_dict(e) for e in data.get("entities", [])],
            "relations": [GraphRelation.from_dict(r) for r in data.get("relations", [])],
        }
