from __future__ import annotations

import json
import re
from typing import Any

from openai import OpenAI

from app.config import Settings
from app.models.schemas import IcpInput, Prospect
from app.services.apify import normalize_profile

def _client(settings: Settings) -> OpenAI:
    if not settings.deepseek_api_key:
        raise ValueError("DEEPSEEK_API_KEY is not set")
    return OpenAI(api_key=settings.deepseek_api_key, base_url=settings.deepseek_base_url)

def _extract_json(text: str) -> Any:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}|\[[\s\S]*\]", text)
        if not match:
            raise
        return json.loads(match.group(0))

def _language_guidance(language: str | None, *, output_language: str = "English") -> str:
    selected = str(language or "both").strip().lower()
    labels = {"english": "English", "amharic": "Amharic", "both": "English and Amharic"}
    if selected not in labels:
        selected = "both"
    return (
        "Understand English and Amharic, including mixed-language profile and ICP text. "
        f"Write structured explanations in {output_language}. Preserve official names and "
        f"use {labels[selected]} for search queries. For both, generate natural query variants "
        "in English and Amharic when relevant. Interpret the meaning faithfully, do not penalize "
        "a profile for using either language, and never fill in missing facts."
    )

def refine_icp(settings: Settings, icp: IcpInput) -> dict[str, Any]:
    """Turn freeform ICP into a brief + Apify LinkedIn search params."""
    client = _client(settings)
    prompt = f"""You are a B2B sales ICP analyst preparing a LinkedIn people search.
{_language_guidance(icp.search_language)}
Given this ICP, return ONLY valid JSON with keys:
- summary (string)
- must_have (string array)
- nice_to_have (string array)
- search_queries (string array, 1-3 LinkedIn people search queries)
- exclusion_notes (string)
- apify_search (object) with optional fields for harvestapi/linkedin-profile-search:
  - searchQuery (string) - best single fuzzy query e.g. "VP Sales SaaS"
  - currentJobTitles (string array) - concrete titles
  - locations (string array) - use full country names e.g. "United Kingdom" not "UK"
  - companyHeadcount (string array) - only codes from: A Self-Employed, B 1-10, C 11-50, D 51-200, E 201-500, F 501-1000, G 1001-5000, H 5001-10000, I 10001+

Search quality rules:
- Return at most 5 titles with direct ownership of the ICP's product, technical integration, operations, or buying decision. Avoid generic executives and unrelated operations roles.
- Build the search query from the strongest buyer role plus the core use case or industry, not a broad title alone.
- Keep the search focused on the ICP's core market and geography. Treat adjacent industries as lower priority.
- When search_language is both, provide both English and natural Amharic query variants in search_queries; keep apify_search.searchQuery as the strongest query and include bilingual variants in search_queries.

ICP:
company: {icp.company_name}
product: {icp.product_description}
roles: {icp.target_roles}
industries: {icp.target_industries}
geographies: {icp.target_geographies}
company_size: {icp.company_size}
extra: {icp.extra_criteria}
search_language: {icp.search_language}
"""
    resp = client.chat.completions.create(
        model=settings.deepseek_model,
        messages=[
            {"role": "system", "content": "Respond with JSON only. No markdown."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
    )
    content = resp.choices[0].message.content or "{}"
    return _extract_json(content)

def score_prospects(
    settings: Settings,
    icp: IcpInput,
    profiles: list[dict[str, Any]],
) -> list[Prospect]:
    """Score Apify LinkedIn profiles against the ICP using DeepSeek."""
    if not profiles:
        return []

    client = _client(settings)
    compact = [normalize_profile(p) for p in profiles]
    for c in compact:
        c.pop("_raw", None)

    prompt = f"""Evaluate each LinkedIn profile against the ICP and score buying fit conservatively.
{_language_guidance(icp.search_language, output_language="English")}
Return ONLY a JSON array. Each item must include name, title, company, linkedin_url, location,
fit_breakdown (integer role_authority 0-25, product_use_case 0-35, industry_market 0-20, geography 0-10, evidence_quality 0-10),
fit_evidence (1-3 short profile-supported facts), fit_gaps (0-3 key unknowns or mismatches), and fit_reason (one or two sentences).

Scoring rules:
- fit_score is the sum of the five breakdown values; the application calculates the total.
- role_authority measures direct ownership or influence over this ICP's product, technology integration, or relevant operations. A senior title alone does not prove buying authority.
- product_use_case measures direct evidence that the person or organization has the problem/use case described by the ICP. Use the ICP's actual domain; for a payment product, look for payment product, transaction operations, receipt verification, or fraud prevention evidence.
- industry_market prioritizes the ICP's named core sectors. Treat generic technology, SaaS, retail, logistics, or digital services as adjacent unless the profile shows a direct use case.
- geography uses only stated current location/market. Do not infer a market from nationality or employer name.
- evidence_quality measures specificity and completeness of profile data, not persuasive writing.
- 90-100 requires direct evidence across role, payment use case, and market; 80-89 requires several strong direct signals with a minor gap; 70-79 means relevant signals exist but an important buying/use-case detail is unconfirmed; 50-69 is adjacent or mostly role/location fit; below 50 is weak.
- Never invent responsibilities, budgets, transaction volume, fraud losses, integration readiness, or product need. Do not present a person as a buyer unless their profile supports it. State unknowns plainly.
- Use profileSummary, currentRoleDescription, industry, and companyDescription when present. Do not ignore specific ICP-relevant evidence in longer text.
- Amharic profile evidence counts equally. When useful, preserve a short original Amharic phrase in fit_evidence and explain its meaning in English; do not invent a translation beyond your confidence.
- Sparse data should lower evidence_quality and temper the explanation. Missing data alone is not proof of mismatch.

ICP:
company: {icp.company_name}
product: {icp.product_description}
roles: {icp.target_roles}
industries: {icp.target_industries}
geographies: {icp.target_geographies}
company_size: {icp.company_size}
extra: {icp.extra_criteria}
search_language: {icp.search_language}

Profiles:
{json.dumps(compact, ensure_ascii=False)}
"""
    resp = client.chat.completions.create(
        model=settings.deepseek_model,
        messages=[
            {"role": "system", "content": "Respond with a JSON array only. No markdown."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    content = resp.choices[0].message.content or "[]"
    data = _extract_json(content)
    if not isinstance(data, list):
        data = data.get("prospects", []) if isinstance(data, dict) else []

    prospects: list[Prospect] = []
    for i, item in enumerate(data):
        raw = profiles[i] if i < len(profiles) else {}
        norm = normalize_profile(raw) if raw else {}
        item = item if isinstance(item, dict) else {}
        raw_breakdown = item.get("fit_breakdown") if isinstance(item.get("fit_breakdown"), dict) else {}
        maxima = {"role_authority": 25, "product_use_case": 35, "industry_market": 20, "geography": 10, "evidence_quality": 10}
        breakdown: dict[str, int] = {}
        for factor, maximum in maxima.items():
            try:
                value = round(float(raw_breakdown.get(factor, 0)))
            except (TypeError, ValueError):
                value = 0
            breakdown[factor] = max(0, min(maximum, value))
        score = sum(breakdown.values())

        def string_list(value: Any) -> list[str]:
            if isinstance(value, list):
                return [str(entry).strip() for entry in value if str(entry).strip()]
            return []

        prospects.append(
            Prospect(
                name=item.get("name") or norm.get("fullName"),
                title=item.get("title") or norm.get("headline"),
                company=item.get("company") or norm.get("company"),
                linkedin_url=item.get("linkedin_url") or norm.get("linkedinUrl"),
                location=item.get("location") or norm.get("location"),
                fit_score=score,
                fit_reason=item.get("fit_reason"),
                fit_breakdown=breakdown,
                fit_evidence=string_list(item.get("fit_evidence")),
                fit_gaps=string_list(item.get("fit_gaps")),
                raw=raw,
            )
        )
    prospects.sort(key=lambda p: p.fit_score or 0, reverse=True)
    return prospects
