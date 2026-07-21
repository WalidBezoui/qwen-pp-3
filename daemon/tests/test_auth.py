"""Tests for auth module."""
import pytest
from daemon.qpp_daemon.auth import AuthError, validate_host, validate_origin_referer
from unittest.mock import MagicMock


def test_auth_error_attributes():
    err = AuthError()
    assert err.code == "AuthError"
