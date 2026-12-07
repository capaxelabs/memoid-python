import inspect
import json
from datetime import datetime, timezone

import httpx
import pytest

from memoid import (
    AddResult,
    AsyncMemoryClient,
    EntityContext,
    MemoidError,
    Memory,
    MemoryClient,
    Project,
    RecallResult,
    UsageStats,
    UserContext,
)

MEMORY_ITEM = {
    "id": "m1",
    "memory": "Likes Italian food",
    "hash": "abc",
    "user_id": "u1",
    "metadata": {"source": "chat"},
    "created_at": "2026-12-07T10:15:30Z",
    "updated_at": "2026-12-07T11:00:00Z",
}

SEARCH_ITEM = {
    "id": "m1",
    "memory": "Likes Italian food",
    "score": 0.87,
    "user_id": "u1",
    "event_date": "2026-12-01",
    "created_at": "2026-12-07T10:15:30Z",
    "updated_at": "2026-12-07T10:15:30Z",
}

PROJECT = {
    "id": "p1",
    "org_id": "o1",
    "name": "Support bot",
    "custom_instructions": "Only keep food facts",
    "custom_categories": "food, travel,,work",
    "created_at": "2026-12-07T10:15:30.123456789+05:30",
    "updated_at": "2026-12-07T10:15:30.1234Z",
}


class Api:
    def __init__(self, routes):
        self.routes = routes
        self.requests = []

    def handler(self, request):
        self.requests.append(request)
        route = self.routes.get((request.method, request.url.path))
        if route is None:
            return httpx.Response(404, json={"message": "Not Found"})
        status, body = route
        if isinstance(body, (dict, list)) or body is None:
            return httpx.Response(status, json=body)
        return httpx.Response(status, text=body)

    @property
    def last(self):
        return self.requests[-1]

    def body(self, index=-1):
        return json.loads(self.requests[index].content)

    def params(self, index=-1):
        return dict(self.requests[index].url.params)


class Runner:
    def __init__(self, client):
        self.client = client

    async def __call__(self, *args, **kwargs):
        method, *args = args
        result = getattr(self.client, method)(*args, **kwargs)
        if inspect.isawaitable(result):
            result = await result
        return result


@pytest.fixture(params=["sync", "async"])
async def make(request):
    clients = []

    def build(routes, handler=None):
        api = Api(routes)
        transport = httpx.MockTransport(handler or api.handler)
        cls = MemoryClient if request.param == "sync" else AsyncMemoryClient
        client = cls("test-key", base_url="https://api.test/", transport=transport)
        clients.append(client)
        return api, Runner(client)

    yield build
    for client in clients:
        closed = client.close()
        if inspect.isawaitable(closed):
            await closed


async def test_add_sends_required_fields_and_parses_results(make):
    api, call = make({("POST", "/v1/memories"): (200, {"results": [
        {"id": "m1", "memory": "Is vegetarian", "event": "ADD"},
        {"id": "m2", "memory": "Loves pasta", "event": "UPDATE", "previous_memory": "Likes pasta"},
    ]})})

    results = await call(
        "add",
        [{"role": "user", "content": "I'm vegetarian"}],
        user_id="u1",
        project_id="p1",
        instructions="Only food",
        update_instructions="Merge",
    )

    assert api.last.method == "POST"
    assert api.last.url.path == "/v1/memories"
    assert api.last.headers["authorization"] == "Bearer test-key"
    assert api.body() == {
        "messages": [{"role": "user", "content": "I'm vegetarian"}],
        "user_id": "u1",
        "project_id": "p1",
        "infer": True,
        "extract_graph": False,
        "instructions": "Only food",
        "update_instructions": "Merge",
    }
    assert results == [
        AddResult(id="m1", memory="Is vegetarian", event="ADD"),
        AddResult(id="m2", memory="Loves pasta", event="UPDATE", previous_memory="Likes pasta"),
    ]


async def test_add_requires_user_id(make):
    _, call = make({})
    with pytest.raises(TypeError):
        await call("add", [{"role": "user", "content": "hi"}])


async def test_get_all_reads_results(make):
    api, call = make({("GET", "/v1/memories"): (200, {"results": [MEMORY_ITEM]})})

    memories = await call("get_all", user_id="u1")

    assert api.params()["user_id"] == "u1"
    assert len(memories) == 1
    memory = memories[0]
    assert isinstance(memory, Memory)
    assert memory.id == "m1"
    assert memory.hash == "abc"
    assert memory.metadata == {"source": "chat"}
    assert memory.created_at == datetime(2026, 12, 7, 10, 15, 30, tzinfo=timezone.utc)


async def test_null_lists_become_empty(make):
    _, call = make({
        ("GET", "/v1/memories"): (200, {"results": None}),
        ("GET", "/v1/projects"): (200, None),
        ("GET", "/v1/memories/m1/history"): (200, None),
        ("GET", "/v1/entities"): (200, {"results": []}),
    })

    assert await call("get_all", user_id="u1") == []
    assert await call("get_projects") == []
    assert await call("history", "m1") == []
    assert await call("get_users") == []


async def test_null_single_objects_raise_not_found(make):
    _, call = make({
        ("GET", "/v1/memories/m1"): (200, None),
        ("PUT", "/v1/memories/m1"): (200, None),
        ("GET", "/v1/projects/p1"): (200, None),
        ("PATCH", "/v1/projects/p1"): (200, None),
    })

    for args in (("get", "m1"), ("update", "m1", "new text"), ("get_project", "p1")):
        with pytest.raises(MemoidError) as err:
            await call(*args)
        assert err.value.status_code == 404
    with pytest.raises(MemoidError) as err:
        await call("update_project", "p1", name="x")
    assert err.value.status_code == 404


async def test_get(make):
    api, call = make({("GET", "/v1/memories/m1"): (200, MEMORY_ITEM)})

    memory = await call("get", "m1")

    assert api.last.method == "GET"
    assert memory.memory == "Likes Italian food"


async def test_search(make):
    api, call = make({("POST", "/v1/search"): (200, {"results": [SEARCH_ITEM]})})

    results = await call("search", "food?", "u1", threshold=0.5, filters={"topic": "food"})

    assert api.body() == {
        "query": "food?",
        "user_id": "u1",
        "limit": 10,
        "threshold": 0.5,
        "filters": {"topic": "food"},
    }
    assert results[0].score == 0.87
    assert results[0].event_date == "2026-12-01"
    assert results[0].created_at is not None


async def test_recall(make):
    api, call = make({("POST", "/v1/recall"): (200, {
        "memories": [SEARCH_ITEM],
        "entities": [{"name": "Alice", "type": "person", "mention_count": 3, "memory_ids": ["m1"]}],
        "relationships": [{"subject": "Alice", "predicate": "likes", "object": "pasta", "strength": 0.9}],
    })})

    result = await call("recall", "what does she eat", "u1", memory_limit=5, include_graph=True)

    assert api.last.url.path == "/v1/recall"
    assert api.body() == {
        "query": "what does she eat",
        "user_id": "u1",
        "memory_limit": 5,
        "include_graph": True,
    }
    assert isinstance(result, RecallResult)
    assert result.memories[0].id == "m1"
    assert result.entities[0].name == "Alice"
    assert result.entities[0].mention_count == 3
    assert result.entities[0].memory_ids == ["m1"]
    assert result.relationships[0].object == "pasta"
    assert result.relationships[0].strength == 0.9


async def test_recall_without_graph(make):
    api, call = make({("POST", "/v1/recall"): (200, {"memories": None})})

    result = await call("recall", "q", user_id="u1")

    assert api.body()["include_graph"] is False
    assert result == RecallResult()


async def test_get_user_context(make):
    api, call = make({("GET", "/v1/context"): (200, {
        "memories": [MEMORY_ITEM],
        "entities": [{"name": "Alice", "type": "person"}],
        "relationships": None,
        "stats": {"total_memories": 1, "total_entities": 1, "total_relationships": 0},
    })})

    context = await call("get_user_context", "u1", agent_id="a1", limit=50)

    assert api.params() == {"user_id": "u1", "agent_id": "a1", "limit": "50"}
    assert isinstance(context, UserContext)
    assert context.memories[0].id == "m1"
    assert context.entities[0].type == "person"
    assert context.relationships == []
    assert context.stats.total_memories == 1
    assert context.stats.total_entities == 1


async def test_update_sends_text(make):
    api, call = make({("PUT", "/v1/memories/m1"): (200, dict(MEMORY_ITEM, memory="Likes Thai food"))})

    memory = await call("update", "m1", "Likes Thai food", metadata={"k": "v"})

    assert api.body() == {"text": "Likes Thai food", "metadata": {"k": "v"}}
    assert memory.memory == "Likes Thai food"


async def test_delete_and_delete_all(make):
    api, call = make({
        ("DELETE", "/v1/memories/m1"): (200, {"message": "memory deleted successfully"}),
        ("DELETE", "/v1/memories"): (200, {"message": "memories deleted successfully"}),
    })

    assert await call("delete", "m1") is True
    assert await call("delete_all", user_id="u1", project_id="p1") is True
    assert api.params() == {"user_id": "u1", "project_id": "p1"}


async def test_history_reads_bare_array(make):
    api, call = make({("GET", "/v1/memories/m1/history"): (200, [
        {"id": "h1", "memory_id": "m1", "new_memory": "Likes pasta", "event": "ADD",
         "created_at": "2026-12-07T10:15:30.5Z"},
        {"id": "h2", "memory_id": "m1", "prev_memory": "Likes pasta", "new_memory": "Loves pasta",
         "event": "UPDATE", "created_at": "2026-12-07T10:20:00.123456789+05:30"},
    ])})

    history = await call("history", "m1")

    assert api.last.url.path == "/v1/memories/m1/history"
    assert [h.event for h in history] == ["ADD", "UPDATE"]
    assert history[0].prev_memory is None
    assert history[0].created_at == datetime(2026, 12, 7, 10, 15, 30, 500000, tzinfo=timezone.utc)
    assert history[1].prev_memory == "Likes pasta"
    assert history[1].new_memory == "Loves pasta"
    assert history[1].created_at is not None
    assert history[1].created_at.microsecond == 123456


async def test_batch_update_maps_items(make):
    api, call = make({("PUT", "/v1/batch"): (200, {"message": "batch update successful"})})

    ok = await call("batch_update", [
        {"id": "m1", "memory": "New one"},
        {"memory_id": "m2", "text": "New two", "metadata": {"k": "v"}},
    ])

    assert ok is True
    assert api.body() == {"memories": [
        {"memory_id": "m1", "text": "New one"},
        {"memory_id": "m2", "text": "New two", "metadata": {"k": "v"}},
    ]}


async def test_batch_update_rejects_bad_items(make):
    api, call = make({})
    with pytest.raises(ValueError):
        await call("batch_update", [{"id": "m1"}])
    assert api.requests == []


async def test_batch_delete(make):
    api, call = make({("DELETE", "/v1/batch"): (200, {"message": "batch delete successful"})})

    assert await call("batch_delete", ["m1", "m2"]) is True
    assert api.body() == {"memories": [{"memory_id": "m1"}, {"memory_id": "m2"}]}


async def test_feedback(make):
    api, call = make({("POST", "/v1/feedback"): (200, {"message": "feedback received"})})

    assert await call("feedback", "m1", "POSITIVE") is True
    assert api.body() == {"memory_id": "m1", "feedback": "POSITIVE"}


async def test_users(make):
    api, call = make({
        ("GET", "/v1/entities"): (200, {"results": [
            {"type": "user", "name": "u1"},
            {"type": "user", "name": "a@b.com"},
        ]}),
        ("DELETE", "/v1/entities/user/a@b.com"): (200, {"message": "entity deleted successfully"}),
        ("DELETE", "/v1/entities/user/john doe"): (200, {"message": "entity deleted successfully"}),
    })

    assert await call("get_users") == ["u1", "a@b.com"]
    assert await call("delete_user", "a@b.com") is True
    assert api.last.url.raw_path == b"/v1/entities/user/a@b.com"
    assert await call("delete_user", "john doe") is True
    assert api.last.url.raw_path == b"/v1/entities/user/john%20doe"


async def test_get_projects_reads_bare_array(make):
    api, call = make({("GET", "/v1/projects"): (200, [PROJECT, {"id": "p2", "name": "Empty"}])})

    projects = await call("get_projects")

    assert api.last.method == "GET"
    assert projects[0].custom_categories == ["food", "travel", "work"]
    assert projects[0].custom_instructions == "Only keep food facts"
    assert projects[0].created_at is not None
    assert projects[0].updated_at == datetime(2026, 12, 7, 10, 15, 30, 123400, tzinfo=timezone.utc)
    assert projects[1].custom_categories == []
    assert projects[1].custom_instructions is None


async def test_get_project(make):
    _, call = make({("GET", "/v1/projects/p1"): (200, PROJECT)})

    project = await call("get_project", "p1")

    assert isinstance(project, Project)
    assert project.id == "p1"
    assert project.org_id == "o1"


async def test_create_project_only_sends_name(make):
    api, call = make({("POST", "/v1/projects"): (200, {"id": "p1", "name": "Bot"})})

    project = await call("create_project", "Bot")

    assert len(api.requests) == 1
    assert api.body() == {"name": "Bot"}
    assert project.name == "Bot"


async def test_create_project_with_settings_follows_with_patch(make):
    api, call = make({
        ("POST", "/v1/projects"): (200, {"id": "p1", "name": "Bot"}),
        ("PATCH", "/v1/projects/p1"): (200, dict(PROJECT, name="Bot")),
    })

    project = await call(
        "create_project",
        "Bot",
        custom_instructions="Only keep food facts",
        custom_categories=["food", "travel"],
    )

    assert [r.method for r in api.requests] == ["POST", "PATCH"]
    assert api.body(0) == {"name": "Bot"}
    assert api.body(1) == {
        "custom_instructions": "Only keep food facts",
        "custom_categories": ["food", "travel"],
    }
    assert project.custom_instructions == "Only keep food facts"
    assert project.custom_categories == ["food", "travel", "work"]


async def test_create_project_rejects_long_instructions(make):
    api, call = make({})
    with pytest.raises(ValueError):
        await call("create_project", "Bot", custom_instructions="x" * 4001)
    assert api.requests == []


async def test_update_project_uses_patch(make):
    api, call = make({("PATCH", "/v1/projects/p1"): (200, dict(PROJECT, custom_categories=""))})

    project = await call("update_project", "p1", name="Renamed", custom_categories=[])

    assert api.last.method == "PATCH"
    assert api.body() == {"name": "Renamed", "custom_categories": []}
    assert project.custom_categories == []


async def test_delete_project(make):
    api, call = make({("DELETE", "/v1/projects/p1"): (200, {"message": "project deleted successfully"})})

    assert await call("delete_project", "p1") is True
    assert api.last.method == "DELETE"


async def test_graph_entities(make):
    entity = {"uid": "0x1", "name": "New York", "type": "city", "org_id": "o1", "memory_ids": ["m1"]}
    api, call = make({
        ("POST", "/v1/graph/entities"): (200, entity),
        ("GET", "/v1/graph/entities"): (200, {"results": [entity]}),
        ("GET", "/v1/graph/entities/New York"): (200, {
            "entity": {"uid": "0x1", "name": "New York", "type": "city"},
            "relationships": [{"subject": "Alice", "predicate": "lives_in", "object": "New York"}],
            "connected": [{"uid": "0x2", "name": "Alice", "type": "person"}],
        }),
        ("DELETE", "/v1/graph/entities/New York"): (200, {"message": "entity deleted successfully"}),
    })

    created = await call("add_entity", "New York", "city", user_id="u1")
    assert api.body() == {"name": "New York", "type": "city", "user_id": "u1"}
    assert created.uid == "0x1"
    assert created.memory_ids == ["m1"]

    entities = await call("get_entities", limit=5)
    assert api.params() == {"limit": "5"}
    assert entities[0].name == "New York"

    context = await call("get_entity", "New York")
    assert api.last.url.raw_path == b"/v1/graph/entities/New%20York"
    assert isinstance(context, EntityContext)
    assert context.entity is not None and context.entity.type == "city"
    assert context.relationships[0].predicate == "lives_in"
    assert context.connected[0].name == "Alice"

    assert await call("delete_entity", "New York") is True
    assert api.last.method == "DELETE"


async def test_graph_relationships(make):
    rel = {"subject": "Alice", "predicate": "works_at", "object": "Acme", "memory_id": "m1"}
    api, call = make({
        ("POST", "/v1/graph/relationships"): (200, {"message": "relationship added successfully"}),
        ("GET", "/v1/graph/relationships"): (200, {"results": [rel]}),
        ("DELETE", "/v1/graph/relationships"): (200, {"message": "relationship deleted successfully"}),
    })

    assert await call("add_relationship", "Alice", "works_at", "Acme", subject_type="person") is True
    assert api.body() == {
        "subject": "Alice",
        "subject_type": "person",
        "predicate": "works_at",
        "object": "Acme",
    }

    rels = await call("get_relationships")
    assert api.params() == {"limit": "100"}
    assert rels[0].memory_id == "m1"

    assert await call("delete_relationship", "Alice", "works_at", "Acme") is True
    assert api.params() == {"subject": "Alice", "predicate": "works_at", "object": "Acme"}


async def test_graph_query_search_extract(make):
    entity = {"uid": "0x2", "name": "Alice", "type": "person"}
    api, call = make({
        ("POST", "/v1/graph/query"): (200, {"results": [entity]}),
        ("POST", "/v1/graph/search"): (200, {"results": [entity]}),
        ("POST", "/v1/graph/extract"): (200, {
            "entities": [entity],
            "relationships": [{"subject": "Alice", "predicate": "likes", "object": "pasta", "memory_id": "m1"}],
        }),
    })

    related = await call("query_graph", "Acme", depth=3)
    assert api.body() == {"entity": "Acme", "depth": 3}
    assert related[0].name == "Alice"

    found = await call("search_graph", "ali")
    assert api.body() == {"query": "ali", "limit": 20}
    assert found[0].uid == "0x2"

    extracted = await call("extract_knowledge", "Alice likes pasta", memory_id="m1")
    assert api.body() == {"text": "Alice likes pasta", "memory_id": "m1"}
    assert extracted.entities[0].name == "Alice"
    assert extracted.relationships[0].object == "pasta"


async def test_usage(make):
    api, call = make({
        ("GET", "/v1/usage/stats"): (200, {
            "stats": {
                "total_api_calls": 120,
                "successful_calls": 118,
                "failed_calls": 2,
                "avg_latency_ms": 41.5,
                "total_memories": 33,
                "top_endpoints": [{"endpoint": "/v1/search", "count": 80}],
            },
            "period": {
                "from": "2026-11-07T10:00:00.123456789+05:30",
                "to": "2026-12-07T10:00:00.123456789+05:30",
                "days": 30,
            },
            "limits": {
                "tier": "pro",
                "rate_limit_per_minute": 600,
                "max_memories": 100000,
                "embedding_dimension": 1536,
            },
        }),
        ("GET", "/v1/usage/daily"): (200, {"usage": [{"date": "2026-12-07", "calls": 12}], "days": 30}),
    })

    stats = await call("get_usage_stats")
    assert isinstance(stats, UsageStats)
    assert stats.total_api_calls == 120
    assert stats.failed_calls == 2
    assert stats.avg_latency_ms == 41.5
    assert stats.top_endpoints[0].endpoint == "/v1/search"
    assert stats.top_endpoints[0].count == 80
    assert stats.period.days == 30
    assert stats.period.start is not None and stats.period.end is not None
    assert stats.limits.tier == "pro"
    assert stats.limits.rate_limit_per_minute == 600

    daily = await call("get_usage_daily")
    assert api.last.url.path == "/v1/usage/daily"
    assert daily[0].date == "2026-12-07"
    assert daily[0].calls == 12


async def test_quota_error(make):
    _, call = make({("POST", "/v1/memories"): (402, {
        "message": "You have used all 1000 memory adds this month",
        "kind": "adds",
        "used": 1000,
        "limit": 1000,
        "plan": "free",
        "resets_at": "2027-01-01T00:00:00Z",
    })})

    with pytest.raises(MemoidError) as info:
        await call("add", [{"role": "user", "content": "hi"}], "u1")

    err = info.value
    assert err.status_code == 402
    assert err.message == "You have used all 1000 memory adds this month"
    assert err.kind == "adds"
    assert err.used == 1000
    assert err.limit == 1000
    assert err.plan == "free"
    assert err.resets_at == datetime(2027, 1, 1, tzinfo=timezone.utc)


@pytest.mark.parametrize("status,body,message", [
    (400, {"message": "user_id is required"}, "user_id is required"),
    (413, {"message": "messages are too long"}, "messages are too long"),
    (429, {"message": "rate limit exceeded"}, "rate limit exceeded"),
    (502, "<html>Bad Gateway</html>", "<html>Bad Gateway</html>"),
    (500, "", "Internal Server Error"),
])
async def test_http_errors(make, status, body, message):
    _, call = make({("POST", "/v1/search"): (status, body)})

    with pytest.raises(MemoidError) as info:
        await call("search", "q", "u1")

    assert info.value.status_code == status
    assert info.value.message == message
    assert info.value.kind is None
    assert str(info.value) == f"{status}: {message}"


async def test_transport_error_is_wrapped(make):
    def fail(request):
        raise httpx.ConnectError("connection refused", request=request)

    _, call = make({}, handler=fail)

    with pytest.raises(MemoidError) as info:
        await call("get", "m1")

    assert info.value.status_code is None
    assert "connection refused" in info.value.message
    assert isinstance(info.value.__cause__, httpx.ConnectError)


def public_methods(cls):
    return {
        name: member
        for name, member in inspect.getmembers(cls, inspect.isfunction)
        if not name.startswith("_")
    }


def test_sync_and_async_clients_match():
    sync_methods = public_methods(MemoryClient)
    async_methods = public_methods(AsyncMemoryClient)

    assert sync_methods.keys() == async_methods.keys()
    for name, method in sync_methods.items():
        other = async_methods[name]
        assert inspect.iscoroutinefunction(other), name
        sync_params = [(p.name, p.default) for p in inspect.signature(method).parameters.values()]
        async_params = [(p.name, p.default) for p in inspect.signature(other).parameters.values()]
        assert sync_params == async_params, name


def test_removed_methods_are_gone():
    for name in ("get_graph",):
        assert not hasattr(MemoryClient, name)
        assert not hasattr(AsyncMemoryClient, name)


def test_version():
    import memoid

    assert memoid.__version__ == "0.3.1"
