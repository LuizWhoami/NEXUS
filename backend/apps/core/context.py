from contextlib import contextmanager
from contextvars import ContextVar
from typing import Optional
import uuid

_current_org_id: ContextVar[Optional[uuid.UUID]] = ContextVar("current_org_id", default=None)
_current_user_id: ContextVar[Optional[uuid.UUID]] = ContextVar("current_user_id", default=None)


def get_current_org_id() -> Optional[uuid.UUID]:
    return _current_org_id.get()


def get_current_user_id() -> Optional[uuid.UUID]:
    return _current_user_id.get()


def set_tenant_context(org_id: Optional[uuid.UUID], user_id: Optional[uuid.UUID] = None):
    org_token = _current_org_id.set(org_id)
    user_token = _current_user_id.set(user_id)
    return org_token, user_token


def reset_tenant_context(tokens) -> None:
    org_token, user_token = tokens
    _current_org_id.reset(org_token)
    _current_user_id.reset(user_token)


@contextmanager
def tenant_context(org_id: Optional[uuid.UUID], user_id: Optional[uuid.UUID] = None):
    tokens = set_tenant_context(org_id=org_id, user_id=user_id)
    try:
        yield
    finally:
        reset_tenant_context(tokens)
