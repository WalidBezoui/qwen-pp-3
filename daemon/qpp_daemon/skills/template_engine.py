"""Safe prompt template interpolation for skills."""
from daemon.qpp_daemon.skills.manifest import SAFE_TEMPLATE_VARS


def interpolate_skill_prompt(prompt: str, context: dict) -> str:
    """Replace safe variables only. Ignore any unknown variables to prevent injection."""
    import re
    # Only replace variables that are in SAFE_TEMPLATE_VARS and present in context
    def replace_match(match: re.Match) -> str:
        var = match.group(1)
        if var in SAFE_TEMPLATE_VARS and var in context:
            # Stringify safely; for dicts/lists, format concisely
            value = context[var]
            if isinstance(value, (dict, list)):
                return str(value)
            return str(value)
        # If unknown or missing, leave as-is (or remove)
        return match.group(0)
    return re.sub(r"\{([a-z_]+)\}", replace_match, prompt)
