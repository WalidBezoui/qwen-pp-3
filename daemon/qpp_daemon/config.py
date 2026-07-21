"""Strict Pydantic config for Qwen-PP daemon."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator, ValidationError


class SystemConfig(BaseModel):
    protocol_version: str = Field(default="1.7")
    run_mode: str = Field(default="manual")
    auto_send: bool = Field(default=False)
    auto_send_min_delay: float = Field(default=5.0, ge=0)
    auto_send_max_delay: float = Field(default=60.0, ge=0)
    max_active_runs: int = Field(default=1, ge=1)


class AuthConfig(BaseModel):
    token_expiry_seconds: int = Field(default=3600, ge=60)
    dashboard_cookie_name: str = Field(default="qpp_session")
    cookie_secure: bool = Field(default=False)
    cookie_http_only: bool = Field(default=True)
    cookie_same_site: str = Field(default="Strict")


class FirewallConfig(BaseModel):
    enabled: bool = Field(default=True)
    redaction_placeholder: str = Field(default="[REDACTED:{label}]")
    audit_without_secret: bool = Field(default=True)


class SandboxConfig(BaseModel):
    default_image: str = Field(default="qwen-pp-sandbox:latest")
    network_disabled: bool = Field(default=True)
    resource_limits: dict[str, Any] = Field(default_factory=lambda: {"cpu_count": 2, "memory": "512m"})
    root_read_only: bool = Field(default=True)
    user: str = Field(default="sandbox")
    mounts: dict[str, bool] = Field(default_factory=lambda: {"workspace": True, "artifacts": True, "secrets": False})


class LocalFallbackConfig(BaseModel):
    enabled: bool = Field(default=False)
    allowlist_first: bool = Field(default=True)
    require_approval: bool = Field(default=True)
    deny_list: list[str] = Field(default_factory=list)


class ApprovalConfig(BaseModel):
    default_idle_timeout_seconds: int = Field(default=1800, ge=1)
    dangerous_actions: list[str] = Field(default_factory=lambda: [
        "repo.apply_patch", "shell.run", "git.commit", "git.push", "package.install", "local_execution_fallback"
    ])


class PolicyConfig(BaseModel):
    tool_metadata_source: bool = Field(default=True)
    config_override_only: bool = Field(default=True)
    hard_denies: list[str] = Field(default_factory=lambda: [
        "unknown_tool", "invalid_schema", "nonce_mismatch", "missing_policy_metadata"
    ])
    overrides: dict[str, dict] = Field(default_factory=dict)


class StateMachineConfig(BaseModel):
    validation_max_strikes: int = Field(default=2, ge=0)
    heartbeat_interval_seconds: int = Field(default=10, ge=1)
    heartbeat_loss_strategy: str = Field(default="RELAY_WAITING")


class MemoryConfig(BaseModel):
    enabled: bool = Field(default=False)
    retrieval_limit: int = Field(default=5, ge=1)


class SkillsConfig(BaseModel):
    builtin_path: str = Field(default="skills/builtin")
    default_skill: str = Field(default="coding_agent")


class LoggingConfig(BaseModel):
    structured: bool = Field(default=True)
    correlation_ids: list[str] = Field(default_factory=lambda: ["run_id", "turn_id", "tool_call_id"])
    redaction_in_logs: bool = Field(default=True)
    secret_audit_log: bool = Field(default=True)


class DaemonConfig(BaseModel):
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=0, ge=0, le=65535)
    log_level: str = Field(default="INFO")
    single_run: bool = Field(default=True)


class Config(BaseModel):
    system: SystemConfig = Field(default_factory=SystemConfig)
    daemon: DaemonConfig = Field(default_factory=DaemonConfig)
    auth: AuthConfig = Field(default_factory=AuthConfig)
    firewall: FirewallConfig = Field(default_factory=FirewallConfig)
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)
    local_fallback: LocalFallbackConfig = Field(default_factory=LocalFallbackConfig)
    approval: ApprovalConfig = Field(default_factory=ApprovalConfig)
    policy: PolicyConfig = Field(default_factory=PolicyConfig)
    state_machine: StateMachineConfig = Field(default_factory=StateMachineConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    skills: SkillsConfig = Field(default_factory=SkillsConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    model_config = {"extra": "forbid"}

    @classmethod
    def from_yaml(cls, path: Path) -> "Config":
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return cls(**data)

    @classmethod
    def from_env(cls) -> "Config":
        data: dict[str, Any] = {}
        for key, value in os.environ.items():
            if key.startswith("QPP_"):
                # Convert QPP_DAEMON_HOST -> daemon.host
                parts = key[4:].lower().split("_")
                # Simple mapping: only support top-level overrides for now
                # More complex nesting would require a parser; here we keep basic
                data[key[4:]] = value
        # For simplicity, load from file first, then overlay env if needed
        # Actual env parsing for nested objects is complex; we'll rely on yaml for structure
        return cls(**data)


def load_config(config_path: str | None = None) -> Config:
    paths: list[Path] = []
    if config_path:
        p = Path(config_path)
        if p.exists():
            paths.append(p)
    # Default paths
    default_home = Path.home() / ".qwen-pp" / "config.yaml"
    if default_home.exists():
        paths.insert(0, default_home)
    # Project-level config
    project_config = Path("configs/default.yaml")
    if project_config.exists():
        paths.append(project_config)
    # If no file exists, use default model
    if not paths:
        return Config()
    # Merge: first file wins for structure, but we take the last existing file as primary
    # Actually let's take the first existing file as base (user config overrides project)
    # For simplicity: use the first path that exists
    for p in paths:
        try:
            return Config.from_yaml(p)
        except ValidationError as exc:
            raise ConfigError(f"Invalid config in {p}: {exc}") from exc
    return Config()


SystemConfig.model_rebuild()
AuthConfig.model_rebuild()
FirewallConfig.model_rebuild()
SandboxConfig.model_rebuild()
LocalFallbackConfig.model_rebuild()
ApprovalConfig.model_rebuild()
PolicyConfig.model_rebuild()
StateMachineConfig.model_rebuild()
MemoryConfig.model_rebuild()
SkillsConfig.model_rebuild()
LoggingConfig.model_rebuild()
DaemonConfig.model_rebuild()
Config.model_rebuild()


class ConfigError(Exception):
    """Typed config error with stable code."""
    code = "ConfigError"
    user_message = "Configuration error. Check your config file or environment variables."
    recovery_hint = "Verify ~/.qwen-pp/config.yaml and QPP_ environment variables."

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail
