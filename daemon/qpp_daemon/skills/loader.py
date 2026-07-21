"""Skill loader combining builtin and custom skills."""
from daemon.qpp_daemon.skills.manifest import load_builtin_skills, load_custom_skills, get_skill_by_name, SkillManifest


def load_all_skills(builtin_path: str = "skills/builtin", custom_path: str = None) -> list[SkillManifest]:
    import pathlib
    bp = pathlib.Path(builtin_path)
    cp = pathlib.Path(custom_path or (pathlib.Path.home() / ".qwen-pp" / "skills"))
    skills = load_builtin_skills(bp)
    skills.extend(load_custom_skills(cp))
    return skills
