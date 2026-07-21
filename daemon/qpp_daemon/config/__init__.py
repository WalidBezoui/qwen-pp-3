"""Re-export from config.py module (shadows package name)."""
import importlib.util
from pathlib import Path

_config_file = Path(__file__).resolve().parent.parent / "config.py"
_spec = importlib.util.spec_from_file_location("daemon.qpp_daemon.config_module", _config_file)
_config_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_config_module)

Config = _config_module.Config
ConfigError = _config_module.ConfigError
SystemConfig = _config_module.SystemConfig
AuthConfig = _config_module.AuthConfig
FirewallConfig = _config_module.FirewallConfig
SandboxConfig = _config_module.SandboxConfig
LocalFallbackConfig = _config_module.LocalFallbackConfig
ApprovalConfig = _config_module.ApprovalConfig
PolicyConfig = _config_module.PolicyConfig
StateMachineConfig = _config_module.StateMachineConfig
MemoryConfig = _config_module.MemoryConfig
SkillsConfig = _config_module.SkillsConfig
LoggingConfig = _config_module.LoggingConfig
DaemonConfig = _config_module.DaemonConfig
load_config = _config_module.load_config
