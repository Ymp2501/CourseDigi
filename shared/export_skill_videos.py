#!/usr/bin/env python3
"""Write the web app's copy of shared/videos/skill_videos.yaml (CONTRACT.md §3b).

Usage:
    python3 shared/export_skill_videos.py      # rewrites web/src/data/skill-videos.json

The web app reads the JSON directly (the videos are static, so they need no API call). validate.py
fails when the JSON is out of date, so run this after every edit to skill_videos.yaml.
"""
import json
import os
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML missing: pip install pyyaml (or use scraper/.venv/bin/python)")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
P_VIDEOS = os.path.join(HERE, "videos", "skill_videos.yaml")
P_SKILLS = os.path.join(HERE, "taxonomy", "skills.yaml")
P_ROLES = os.path.join(HERE, "taxonomy", "roles.yaml")
P_WEB = os.path.join(REPO, "web", "src", "data", "skill-videos.json")


def _load(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def field_skills(roles_doc, have):
    """{fieldId: [skillId, ...]}: the skills a field's roles need, most-needed first (required skills
    count 2, nice-to-have 1; ties by first appearance). Only skills that have a video."""
    out = {}
    for fld in roles_doc.get("fields") or []:
        score, order = {}, []
        for r in roles_doc.get("roles") or []:
            if r.get("field") != fld["id"]:
                continue
            for weight, key in ((2, "required_skills"), (1, "nice_skills")):
                for sid in r.get(key) or []:
                    if sid not in score:
                        order.append(sid)
                    score[sid] = score.get(sid, 0) + weight
        ranked = sorted(order, key=lambda s: (-score[s], order.index(s)))
        out[fld["id"]] = [s for s in ranked if s in have]
    return out


def web_copy(doc, skills_doc=None, roles_doc=None):
    """The JSON the web app ships: {checkedAt, videos: {skillId: {...}}, fields: {fieldId: [skillId]}}."""
    skills_doc = skills_doc if skills_doc is not None else _load(P_SKILLS)
    roles_doc = roles_doc if roles_doc is not None else _load(P_ROLES)
    names = {s["id"]: s["name"] for s in skills_doc.get("skills") or []}
    videos = {}
    for v in doc.get("videos") or []:
        name = names.get(v["skill"]) or {"en": v["skill"], "hi": v["skill"]}
        videos[v["skill"]] = {
            "skillName": {"en": name["en"], "hi": name["hi"]},
            "youtubeId": v["youtube_id"],
            "title": v["title"],
            "channel": v["channel"],
            "language": v["language"],
            "minutes": v["minutes"],
            "views": v["views"],
        }
    return {
        "_comment": "Generated from shared/videos/skill_videos.yaml by shared/export_skill_videos.py - do not edit by hand.",
        "checkedAt": str(doc.get("checked_at")),
        "videos": videos,
        "fields": field_skills(roles_doc, set(videos)),
    }


def render(doc):
    return json.dumps(web_copy(doc), ensure_ascii=False, indent=1) + "\n"


def main():
    with open(P_VIDEOS, encoding="utf-8") as f:
        doc = yaml.safe_load(f)
    os.makedirs(os.path.dirname(P_WEB), exist_ok=True)
    with open(P_WEB, "w", encoding="utf-8") as f:
        f.write(render(doc))
    print(f"wrote {os.path.relpath(P_WEB, REPO)} ({len(doc.get('videos') or [])} videos)")


if __name__ == "__main__":
    main()
