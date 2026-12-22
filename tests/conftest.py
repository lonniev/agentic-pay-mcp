"""Shared fixtures for agentic-pay-mcp."""

from __future__ import annotations

import pytest

from agentic_pay_mcp.courier import MemoryCourier, configure_courier, reset_courier
from agentic_pay_mcp.store import MemoryStore, configure_store, reset_store
from tests.helpers import new_patron


@pytest.fixture
def store() -> MemoryStore:
    reset_store()
    memory = MemoryStore()
    configure_store(memory)
    yield memory
    reset_store()


@pytest.fixture
def courier() -> MemoryCourier:
    reset_courier()
    memory = MemoryCourier()
    configure_courier(memory)
    yield memory
    reset_courier()


@pytest.fixture
def patron():
    return new_patron()
