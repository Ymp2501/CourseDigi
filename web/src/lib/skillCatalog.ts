// The skills catalogue, fetched once per visit (the picker, the questions and the plan pages share it).
import * as api from '../api';
import type { SkillCatalog, SkillCatalogItem, SkillGroup } from '../api';

let cache: Promise<SkillCatalog> | undefined;

export function loadSkillCatalog(): Promise<SkillCatalog> {
  cache ??= api.getSkillCatalog().catch((e: unknown) => {
    cache = undefined; // try again next time
    throw e;
  });
  return cache;
}

export function findSkill(cat: SkillCatalog | undefined, id: string): { skill: SkillCatalogItem; group: SkillGroup } | undefined {
  for (const group of cat?.groups ?? []) {
    const skill = group.skills.find((s) => s.id === id);
    if (skill) return { skill, group };
  }
  return undefined;
}

/** For search: lower case, NFC, no nukta (so "फ़ोन" matches "फोन"). */
export const normText = (s: string) => s.normalize('NFC').replace(/़/g, '').toLowerCase().trim();
