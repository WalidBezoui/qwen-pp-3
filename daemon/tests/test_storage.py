"""Tests for storage module."""
import pytest
from daemon.qpp_daemon.storage import create_storage_dirs, DIRECTORYS


def test_create_storage_dirs():
    create_storage_dirs()
    for d in DIRECTORYS:
        assert d.exists() and d.is_dir()
