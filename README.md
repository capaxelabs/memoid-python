# Memoid Python SDK

Python SDK for [Memoid](https://memoid.dev), the memory layer for AI apps.

## Installation

```bash
pip install memoid
```

Needs Python 3.8 or newer.

## Quick start

```python
from memoid import MemoryClient

client = MemoryClient("your-api-key")

results = client.add(
    messages=[
        {"role": "user", "content": "I'm vegetarian and love Italian food"},
        {"role": "assistant", "content": "Got it. I'll remember that."},
    ],
    user_id="user_123",
)

for result in results:
    print(result.event, result.memory)  # ADD, UPDATE, DELETE or NONE

hits = client.search("What does the user eat?", user_id="user_123")

for hit in hits:
    print(f"{hit.memory} (score: {hit.score:.2f})")
```

`add`, `search`, `recall` and `get_user_context` need a `user_id`.

## Async

`AsyncMemoryClient` has the same methods. Each one is a coroutine.

```python
from memoid import AsyncMemoryClient

async with AsyncMemoryClient("your-api-key") as client:
    await client.add(
        messages=[{"role": "user", "content": "My favorite color is blue"}],
        user_id="user_123",
    )
    hits = await client.search("favorite color", user_id="user_123")
```

## Recall context for an agent

`recall` finds the memories that match a query in one call. With `include_graph=True` it also returns the entities and relationships linked to those memories.

```python
context = client.recall("Plan a dinner", user_id="user_123", include_graph=True)

facts = [m.memory for m in context.memories]
people = [e.name for e in context.entities if e.type == "person"]
```

To load everything stored for a user, for example to show it in a UI, use `get_user_context`:

```python
context = client.get_user_context("user_123")
print(context.stats.total_memories, len(context.entities))
```

## Errors

A failed request raises `MemoidError`. It has `status_code` and `message`. When you run out of monthly quota the API returns 402, and the error also carries `kind` (`"adds"` or `"searches"`), `used`, `limit`, `plan` and `resets_at`.

```python
from memoid import MemoidError

try:
    client.add(messages, user_id="user_123")
except MemoidError as err:
    if err.status_code == 402:
        print(f"You used {err.used} of {err.limit} {err.kind}. Resets on {err.resets_at:%B %d}.")
    elif err.status_code == 429:
        print("Rate limited. Try again in a minute.")
    else:
        raise
```

Other codes to expect: 400 for a bad request, 413 when the messages are longer than 64,000 characters. Network failures and timeouts also raise `MemoidError`, with `status_code` set to `None`.

## Client options

```python
MemoryClient(api_key, base_url="https://api.memoid.dev", timeout=30.0, transport=None)
```

`transport` takes any `httpx` transport. Tests can pass `httpx.MockTransport`.

## API reference

### Memories

| Method | Returns |
| --- | --- |
| `add(messages, user_id, agent_id=None, run_id=None, project_id=None, metadata=None, infer=True, extract_graph=False, instructions=None, update_instructions=None)` | List of `AddResult` with `id`, `memory`, `event` and `previous_memory` |
| `get(memory_id)` | `Memory` |
| `get_all(user_id=None, agent_id=None, run_id=None, project_id=None)` | List of `Memory`. Pass at least one filter. Returns up to 100 memories. |
| `search(query, user_id, agent_id=None, run_id=None, project_id=None, limit=10, threshold=None)` | List of `SearchResult` with a `score` |
| `recall(query, user_id, agent_id=None, run_id=None, project_id=None, memory_limit=None, threshold=None, include_graph=False)` | `RecallResult` with `memories`, `entities` and `relationships`. The API defaults to 5 memories and a 0.3 threshold. |
| `get_user_context(user_id, agent_id=None, limit=None)` | `UserContext` with `memories`, `entities`, `relationships` and `stats`. Up to 500 memories by default. |
| `update(memory_id, memory)` | The updated `Memory` |
| `delete(memory_id)` | `True` |
| `delete_all(user_id=None, agent_id=None, run_id=None, project_id=None)` | `True`. Pass at least one filter. |
| `history(memory_id)` | List of `MemoryHistory` with `event`, `prev_memory`, `new_memory` and `created_at` |
| `batch_update(memories)` | `True`. Each item is `{"id": "...", "memory": "new text"}`. |
| `batch_delete(memory_ids)` | `True` |
| `feedback(memory_id, feedback, feedback_reason=None)` | `True` |

### Users

| Method | Returns |
| --- | --- |
| `get_users()` | List of user IDs that have memories |
| `delete_user(user_id)` | `True`. Deletes every memory for that user. |

### Projects

| Method | Returns |
| --- | --- |
| `get_projects()` | List of `Project` |
| `get_project(project_id)` | `Project` |
| `create_project(name, custom_instructions=None, custom_categories=None)` | `Project` |
| `update_project(project_id, name=None, custom_instructions=None, custom_categories=None)` | `Project` |
| `delete_project(project_id)` | `True` |

`custom_instructions` can be up to 4,000 characters. `custom_categories` is a list of strings. Pass `[]` to clear it.

### Knowledge graph

| Method | Returns |
| --- | --- |
| `add_entity(name, entity_type, user_id=None)` | `GraphEntity` |
| `get_entities(limit=100)` | List of `GraphEntity` |
| `get_entity(name)` | `EntityContext` with `entity`, `relationships` and `connected` |
| `delete_entity(name)` | `True` |
| `add_relationship(subject, predicate, object, subject_type=None, object_type=None, memory_id=None)` | `True`. Types default to `"entity"`. |
| `get_relationships(limit=100)` | List of `GraphRelationship` |
| `delete_relationship(subject, predicate, object)` | `True` |
| `query_graph(entity, depth=2)` | List of `GraphEntity` linked to `entity` |
| `search_graph(query, limit=20)` | List of `GraphEntity` whose name matches |
| `extract_knowledge(text, memory_id=None, user_id=None)` | `ExtractResult` with the stored `entities` and `relationships`. Counts toward your add quota. |

### Usage

| Method | Returns |
| --- | --- |
| `get_usage_stats()` | `UsageStats` for the last 30 days: call counts, `avg_latency_ms`, `total_memories`, `top_endpoints`, `period` and `limits` |
| `get_usage_daily()` | List of `DailyUsage` with `date` and `calls` for the last 30 days |

## Upgrading from 0.2

- `add` now needs `user_id` and returns `AddResult` objects. It used to return an empty list.
- `search` now needs `user_id`.
- `batch_update` and `batch_delete` return `True`. `batch_delete` takes a list of memory IDs.
- `get_graph` is gone. `get_entities` now lists knowledge graph entities. Use `get_users` for user IDs.
- `Project.custom_categories` is always a list.
- `UsageStats` and `DailyUsage` now match the API fields.
- Errors raise `MemoidError` instead of `httpx.HTTPStatusError`.

## Development

```bash
uv run --with pytest --with pytest-asyncio --with httpx pytest
uv build
```

## License

MIT
