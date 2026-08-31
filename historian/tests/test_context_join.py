import pytest
from unittest.mock import MagicMock
from historian.context_join import ContextJoinService

def test_context_join_service_init():
    service = ContextJoinService("test_url", 10.0)
    assert service._database_url == "test_url"
    assert service._interval_s == 10.0

def test_context_join_service_default_interval():
    service = ContextJoinService("test_url")
    assert getattr(service, '_interval_s', 5.0) == 5.0
