"""Tests for storage module."""
import pytest
from daemon.qpp_daemon.storage import create_storage_dirs, DIRECTORIES


def test_create_storage_dirs():
    create_storage_dirs()
    for d in DIRECTORIES:
        assert d.exists() and d.is_dir()
