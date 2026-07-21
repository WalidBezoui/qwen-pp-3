"""Doctor checks for sandbox environment."""
from daemon.qpp_daemon.sandbox.supervisor import SandboxSupervisor
from daemon.qpp_daemon.sandbox.local_fallback import is_command_approved


def check_sandbox():
    supervisor = SandboxSupervisor()
    health = supervisor.health_check()
    return {
        "sandbox_available": health["healthy"],
        "docker_available": health["docker_available"],
        "podman_available": health["podman_available"],
        "runtime": health["runtime"],
        "version": health.get("version"),
        "status": "healthy" if health["healthy"] else "unavailable",
    }


def check_local_fallback():
    return {
        "enabled": False,  # Default is disabled
        "approval_required": True,
        "allowlist_first": True,
        "status": "disabled_by_default",
    }
