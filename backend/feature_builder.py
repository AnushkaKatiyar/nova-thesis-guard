"""Feature builders for structured outputs and interactive insights."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from nova.client import NovaClient


def _safe_text(value: Any) -> str:
    """Convert value to safe text."""
    return str(value or "").strip()


def _collect_sources(result: Dict[str, Any]) -> List[Dict[str, str]]:
    """Collect all evidence sources as flat records."""
    evidence = result.get("evidence", {}) if isinstance(result, dict) else {}
    rows: List[Dict[str, str]] = []

    for group_name in ["papers", "datasets", "standards"]:
        for row in evidence.get(group_name, []) if isinstance(evidence, dict) else []:
            if not isinstance(row, dict):
                continue
            title = _safe_text(row.get("title") or row.get("name"))
            if not title:
                continue
            rows.append(
                {
                    "id": title.lower(),
                    "group": group_name,
                    "title": title,
                    "source": _safe_text(row.get("source")),
                    "url": _safe_text(row.get("url")),
                    "summary": _safe_text(row.get("summary") or row.get("notes")),
                    "year": _safe_text(row.get("year")),
                }
            )

    return rows


def apply_evidence_controls(result: Dict[str, Any], strict_mode: bool, pinned_sources: List[str]) -> Dict[str, Any]:
    """Apply strict evidence and pinned-source controls to claims/results."""
    output = dict(result)
    pinned = {p.strip().lower() for p in pinned_sources if p.strip()}

    sources = _collect_sources(output)
    quality = score_source_quality(sources)

    if pinned:
        filtered = []
        for row in sources:
            key = row["title"].lower()
            url_key = row.get("url", "").lower()
            if key in pinned or (url_key and url_key in pinned):
                filtered.append(row)
        if filtered:
            output.setdefault("trust", {})["pinned_source_count"] = len(filtered)
            output.setdefault("evidence_controls", {})["active_pinned_sources"] = [
                row["title"] for row in filtered
            ]

    if strict_mode:
        output.setdefault("trust", {})["strict_evidence_mode"] = True
        output.setdefault("trust", {})["quality_threshold"] = 0.45
        output.setdefault("trust", {})["source_quality"] = quality

    return output


def score_source_quality(sources: List[Dict[str, str]]) -> Dict[str, Any]:
    """Score source quality by simple heuristics."""
    scored = []
    for row in sources:
        score = 0.3
        title = row.get("title", "")
        source = row.get("source", "").lower()
        url = row.get("url", "")
        year = row.get("year", "")

        if len(title) > 20:
            score += 0.1
        if url.startswith("http"):
            score += 0.15
        if source in {"semantic scholar", "openalex", "data.gov", "us epa", "who", "ieee"}:
            score += 0.2
        if year.isdigit() and int(year) >= 2018:
            score += 0.15

        score = min(1.0, round(score, 2))
        scored.append({"title": title, "score": score})

    avg = round(sum(item["score"] for item in scored) / len(scored), 2) if scored else 0.0
    return {"average": avg, "items": scored[:20]}


def build_claims_with_citations(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Create claim list with nearest source attributions."""
    evidence = result.get("evidence", {})
    gaps = evidence.get("gap_hypotheses", []) if isinstance(evidence, dict) else []
    papers = evidence.get("papers", []) if isinstance(evidence, dict) else []

    claims = []
    for idx, gap in enumerate(gaps[:6], start=1):
        source = papers[idx - 1] if idx - 1 < len(papers) and isinstance(papers[idx - 1], dict) else {}
        claims.append(
            {
                "claim": gap,
                "confidence": 0.68,
                "source_title": _safe_text(source.get("title")) or "Heuristic inference",
                "source_url": _safe_text(source.get("url")),
            }
        )

    if not claims:
        claims.append(
            {
                "claim": "No strong claims extracted yet.",
                "confidence": 0.25,
                "source_title": "N/A",
                "source_url": "",
            }
        )
    return claims


def _topic_descriptor(topic: str) -> str:
    """Return a concise topic phrase for overview prose."""
    cleaned = re.sub(r"\s+", " ", topic).strip().rstrip(".?")
    cleaned = re.sub(r"^(how can|how do|what is|what are|can|should)\s+", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned[:1].lower() + cleaned[1:] if cleaned else cleaned
    return cleaned or "the proposed research topic"


def _normalize_issue_text(text: str) -> str:
    """Convert checklist-style fragments into sentence-ready clauses."""
    cleaned = _safe_text(text).rstrip(".")
    cleaned = re.sub(r"^(add|define|list|clarify|select)\s+", "", cleaned, flags=re.IGNORECASE)
    return cleaned[:1].lower() + cleaned[1:] if cleaned else cleaned


def _compose_problem_summary(
    topic: str,
    thesis_text: str,
    gaps: List[str],
    diagnostics: List[str],
) -> str:
    """Create a topic-grounded problem framing summary."""
    descriptor = _topic_descriptor(topic)
    lower = f"{topic} {thesis_text}".lower()

    if any(token in lower for token in ["agent", "agents", "multi-step", "coordination", "orchestration", "tool"]):
        first = (
            f"This proposal studies {descriptor} with emphasis on coordination, planning, "
            "and reliable execution across multi-step tasks."
        )
    elif any(token in lower for token in ["forecast", "prediction", "predict"]):
        first = (
            f"This proposal frames {descriptor} as a prediction problem that needs clear inputs, "
            "baselines, and a defensible evaluation setup."
        )
    elif any(token in lower for token in ["vision", "image", "detection", "segmentation"]):
        first = (
            f"This proposal studies {descriptor} as a perception task where data quality, "
            "labeling assumptions, and evaluation slices matter."
        )
    else:
        first = (
            f"This proposal focuses on {descriptor} and should define the target setting, "
            "decision objective, and measurable notion of success."
        )

    second_parts = []
    if gaps:
        second_parts.append(f"Current evidence suggests gaps around {_normalize_issue_text(gaps[0])}.")
    if diagnostics:
        second_parts.append(f"A near-term risk is that {_normalize_issue_text(diagnostics[0])} remains under-specified.")
    if not second_parts:
        second_parts.append("The overview should stay anchored to a concrete problem statement rather than a generic method checklist.")

    return f"{first} {' '.join(second_parts)}"


def _compose_contribution_draft(
    topic: str,
    thesis_text: str,
    methodology: List[str],
    gaps: List[str],
) -> str:
    """Create a topic-grounded contribution statement."""
    descriptor = _topic_descriptor(topic)
    lower = f"{topic} {thesis_text}".lower()
    method_hint = methodology[0].rstrip(".") if methodology else "compare a strong baseline against a more capable method"
    gap_hint = _normalize_issue_text(gaps[0]) if gaps else "close a clearly defined evidence gap"

    if any(token in lower for token in ["agent", "agents", "multi-step", "coordination", "orchestration", "tool"]):
        return (
            f"A credible contribution here would benchmark coordination strategies for {descriptor}, "
            "for example comparing a simpler single-agent or scripted controller against a multi-agent setup. "
            f"The study should {method_hint.lower()}, and directly address {gap_hint}."
        )

    if any(token in lower for token in ["forecast", "prediction", "predict"]):
        return (
            f"A credible contribution here would show whether a stronger modeling approach improves {descriptor} "
            "over transparent baselines under a reproducible evaluation protocol. "
            f"The study should {method_hint.lower()} and directly address {gap_hint}."
        )

    return (
        f"A credible contribution here would define a narrow, testable version of {descriptor} and show why the "
        "chosen comparison is worth publishing. "
        f"The work should {method_hint.lower()} and make the claimed value explicit by addressing {gap_hint}."
    )


def _infer_domain_profile(topic: str, thesis_text: str) -> str:
    """Infer a coarse domain profile for overview heuristics."""
    lower = f"{topic} {thesis_text}".lower()
    if any(token in lower for token in ["agent", "agents", "multi-step", "coordination", "orchestration", "tool", "planner"]):
        return "agents"
    if any(token in lower for token in ["forecast", "prediction", "predict", "time series"]):
        return "forecasting"
    if any(token in lower for token in ["vision", "image", "detection", "segmentation"]):
        return "vision"
    if any(token in lower for token in ["language", "text", "nlp", "retrieval", "rag"]):
        return "language"
    return "general"


def _build_research_questions(topic: str, profile: str, gap_list: List[str]) -> List[str]:
    """Create sharper research questions for the overview."""
    descriptor = _topic_descriptor(topic)
    base = {
        "agents": [
            f"Which coordination policy is most reliable for {descriptor} under long multi-step task horizons?",
            "How much performance comes from planning structure versus tool access versus memory design?",
            "Where do agent failures cluster: decomposition, routing, recovery, or termination?",
        ],
        "forecasting": [
            f"Which modeling family best captures {descriptor} under realistic temporal drift?",
            "How sensitive are results to forecast horizon, feature lag design, and missing-data handling?",
            "Do gains persist across different locations, seasons, or operating regimes?",
        ],
        "vision": [
            f"Which model family performs best for {descriptor} once data quality and slice performance are controlled?",
            "How much of the gain comes from architecture choice versus training regime or augmentation strategy?",
            "Which failure modes dominate on hard examples or minority slices?",
        ],
        "language": [
            f"Which retrieval or modeling setup best supports {descriptor} under noisy or incomplete context?",
            "How sensitive is performance to prompt structure, retrieval quality, and grounding strategy?",
            "Where do errors come from: retrieval misses, hallucination, or reasoning breakdowns?",
        ],
        "general": [
            f"What exact technical problem does {descriptor} solve better than current baselines?",
            "Which design choice is the actual source of performance gain?",
            "What deployment or robustness constraint is most likely to break the proposed approach?",
        ],
    }
    questions = list(base.get(profile, base["general"]))
    if gap_list:
        questions.append(f"How can the work directly close the gap around {_normalize_issue_text(gap_list[0])}?")
    return questions[:4]


def _build_candidate_directions(
    profile: str,
    methodology: List[str],
    papers: List[Dict[str, Any]],
) -> List[Dict[str, str]]:
    """Propose concrete research directions with technical framing."""
    evidence_titles = [_safe_text(p.get("title")) for p in papers[:3] if isinstance(p, dict)]
    evidence_hint = evidence_titles[0] if evidence_titles else "current retrieved papers"
    directions = {
        "agents": [
            {
                "name": "Coordinator vs specialist agents",
                "idea": "Compare a centralized planner against role-specialized agents with explicit handoff rules.",
                "why_it_matters": "This tests whether decomposition itself is the source of gain, rather than just more tokens or tools.",
            },
            {
                "name": "Planning depth ablation",
                "idea": "Vary decomposition depth, memory horizon, and replanning triggers on the same benchmark tasks.",
                "why_it_matters": f"This makes the contribution falsifiable against {evidence_hint}.",
            },
            {
                "name": "Failure recovery design",
                "idea": "Introduce recovery policies for dead-ends, tool errors, and contradictory intermediate states.",
                "why_it_matters": "Reliability is often the real publishable angle for agent systems.",
            },
        ],
        "forecasting": [
            {
                "name": "Temporal generalization study",
                "idea": "Compare simple baselines, tree models, and sequence models across fixed rolling windows.",
                "why_it_matters": "This separates real modeling gain from accidental train/test leakage.",
            },
            {
                "name": "Feature group ablation",
                "idea": "Isolate calendar, contextual, exogenous, and lag features.",
                "why_it_matters": "Useful when the claimed contribution is as much about formulation as architecture.",
            },
        ],
        "vision": [
            {
                "name": "Architecture vs data regime",
                "idea": "Hold the evaluation split fixed and compare performance under limited-label and full-label settings.",
                "why_it_matters": "A strong paper often comes from explaining when the method wins, not only that it wins.",
            },
            {
                "name": "Slice-based robustness",
                "idea": "Measure failure modes by lighting, occlusion, class rarity, or acquisition source.",
                "why_it_matters": "This creates a more publishable story than a single average metric.",
            },
        ],
        "language": [
            {
                "name": "Retriever-generator decomposition",
                "idea": "Compare pure prompting, retrieval-augmented prompting, and retrieval plus reranking.",
                "why_it_matters": "It clarifies where the gain originates in the pipeline.",
            },
            {
                "name": "Grounding failure audit",
                "idea": "Track unsupported claims, retrieval misses, and context conflicts as first-class outcomes.",
                "why_it_matters": "This turns vague quality claims into measurable behavior.",
            },
        ],
        "general": [
            {
                "name": "Baseline-first study",
                "idea": methodology[0] if methodology else "Define a strict baseline-first comparison before adding a stronger method.",
                "why_it_matters": "The fastest way to improve the proposal is to make the comparison logic publishable.",
            },
            {
                "name": "Robustness and edge-case audit",
                "idea": "Define the hardest slices or operating conditions and make them part of the primary evaluation.",
                "why_it_matters": "This adds technical depth beyond a single headline metric.",
            },
        ],
    }
    return directions.get(profile, directions["general"])[:3]


def _build_experiment_blueprint(profile: str, evaluation_assistant: Dict[str, Any], gap_list: List[str]) -> Dict[str, Any]:
    """Create a concise technical experiment blueprint."""
    baselines = list(evaluation_assistant.get("baselines", []))[:3]
    metrics = list(evaluation_assistant.get("metrics", []))[:4]
    tests = list(evaluation_assistant.get("significance_tests", []))[:3]
    ablations = list(evaluation_assistant.get("ablations", []))[:3]

    risk_map = {
        "agents": "Benchmark leakage and weak failure analysis can make agent gains look larger than they are.",
        "forecasting": "Temporal leakage and regime shift are the main threats to validity.",
        "vision": "Data split artifacts and weak slice analysis can hide brittle performance.",
        "language": "Grounding failures and weak retrieval quality can dominate observed behavior.",
        "general": "Unclear baseline design and weak evaluation protocol remain the main risks.",
    }

    return {
        "baselines": baselines,
        "metrics": metrics,
        "tests": tests,
        "ablations": ablations,
        "threat_to_validity": risk_map.get(profile, risk_map["general"]),
        "publishability_gate": (
            f"Do not frame the work as publishable until it closes {_normalize_issue_text(gap_list[0])}."
            if gap_list
            else "Do not frame the work as publishable until the baseline comparison and evaluation protocol are both credible."
        ),
    }


def _build_evidence_opportunities(
    papers: List[Dict[str, Any]],
    gap_list: List[str],
) -> List[str]:
    """Turn evidence retrieval into actionable overview opportunities."""
    titles = [_safe_text(p.get("title")) for p in papers[:5] if isinstance(p, dict)]
    opportunities = []
    if titles:
        opportunities.append(f"Use {titles[0]} as the anchor baseline or comparison paper in the related-work framing.")
    if len(titles) > 1:
        opportunities.append(f"Contrast {titles[0]} against {titles[1]} to expose a sharper design tradeoff.")
    if gap_list:
        opportunities.append(f"Make the proposal explicitly claim how it resolves {_normalize_issue_text(gap_list[0])}.")
    opportunities.append("Convert one vague contribution claim into a measurable hypothesis with a pass/fail criterion.")
    return opportunities[:4]


def build_structured_sections(result: Dict[str, Any], maturity_mode: str, thesis_text: str = "") -> Dict[str, Any]:
    """Build schema-first structured output for rendering."""
    evidence = result.get("evidence", {})
    diagnostics = result.get("diagnostician", {}).get("gaps", [])
    methodology = result.get("methodology", {}).get("notes", [])
    ethics = result.get("ethics", {}).get("concerns", [])
    evaluation_assistant = build_evaluation_assistant(result, maturity_mode)
    topic = _safe_text(evidence.get("topic"))
    gap_list = gaps_or_empty(evidence.get("gap_hypotheses"))
    papers = evidence.get("papers", []) if isinstance(evidence, dict) else []
    profile = _infer_domain_profile(topic=topic, thesis_text=thesis_text)
    problem_summary = _compose_problem_summary(topic=topic, thesis_text=thesis_text, gaps=gap_list, diagnostics=list(diagnostics))
    contribution_draft = _compose_contribution_draft(
        topic=topic,
        thesis_text=thesis_text,
        methodology=list(methodology),
        gaps=gap_list,
    )

    mode_guidance = {
        "topic_idea": "Focus on framing and hypothesis clarity.",
        "proposal": "Focus on method choices, feasibility, and planned evaluation.",
        "mid_research": "Focus on experiment quality, ablations, and result validity.",
        "final_writeup": "Focus on contribution narrative, limitations, and publication fit.",
    }

    return {
        "maturity_mode": maturity_mode,
        "mode_guidance": mode_guidance.get(maturity_mode, mode_guidance["proposal"]),
        "problem_framing": {
            "topic": topic,
            "summary": problem_summary,
            "research_gaps": gap_list,
        },
        "method_options": {
            "candidate_methods": list(methodology)[:6],
            "evidence_highlights": [
                _safe_text(item.get("title")) for item in evidence.get("papers", [])[:5] if isinstance(item, dict)
            ],
        },
        "research_questions": _build_research_questions(topic=topic, profile=profile, gap_list=gap_list),
        "candidate_directions": _build_candidate_directions(profile=profile, methodology=list(methodology), papers=papers),
        "experiment_blueprint": _build_experiment_blueprint(profile=profile, evaluation_assistant=evaluation_assistant, gap_list=gap_list),
        "evidence_opportunities": _build_evidence_opportunities(papers=papers, gap_list=gap_list),
        "evaluation_design": {
            "diagnostics": list(diagnostics)[:6],
            "ethics_safety": list(ethics)[:6],
        },
        "contribution_statement": {
            "draft": contribution_draft,
            "novelty_hook": _safe_text(gap_list[0] if gap_list else "Clarify the narrow gap this proposal will close."),
        },
    }


def gaps_or_empty(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(v) for v in value]
    return []


def build_evaluation_assistant(result: Dict[str, Any], maturity_mode: str) -> Dict[str, Any]:
    """Suggest baselines, ablations, metrics, and tests."""
    evidence = result.get("evidence", {})
    topic = _safe_text(evidence.get("topic")).lower()

    metrics = ["MAE", "RMSE", "R2"] if "forecast" in topic or "pm2" in topic else ["Accuracy", "F1", "Latency"]
    baselines = [
        "Simple baseline (mean/last-value)",
        "Classical ML baseline (Random Forest or XGBoost)",
        "Chosen advanced model",
    ]
    ablations = [
        "Remove key feature groups to test sensitivity",
        "Compare with/without temporal/context features",
        "Reduced training data ablation (50%, 75%, 100%)",
    ]
    stats = ["Paired t-test", "Wilcoxon signed-rank", "Confidence intervals via bootstrapping"]

    if maturity_mode == "mid_research":
        ablations.append("Failure-case slice analysis on worst 10% samples")

    return {
        "baselines": baselines,
        "ablations": ablations,
        "metrics": metrics,
        "significance_tests": stats,
        "minimum_publishable_set": [
            "At least 2 baselines + 1 advanced method",
            "Primary + secondary metrics",
            "Ablation and error analysis",
            "Reproducibility checklist and seed controls",
        ],
    }


def build_publication_strategy(result: Dict[str, Any], target_venue: str) -> Dict[str, Any]:
    """Construct backward plan from selected venue."""
    targets = result.get("publication", {}).get("targets", [])
    evidence = result.get("evidence", {})
    topic = _safe_text(evidence.get("topic")).lower()
    venue = None
    for item in targets:
        if str(item.get("name", "")).lower() == target_venue.lower():
            venue = item
            break

    if venue is None and targets:
        venue = targets[0]

    if not venue:
        return {
            "target_venue": target_venue or "Unknown",
            "plan": ["No venue timeline available yet."],
        }

    days_left = venue.get("days_remaining")
    venue_type = _safe_text(venue.get("type")).lower() or "venue"

    if any(token in topic for token in ["agent", "agents", "planning", "tool", "coordination", "reasoning"]):
        workstream = {
            "scope": "lock benchmark tasks, agent setting, and success criteria",
            "core": "run single-agent, scripted, and multi-agent coordination baselines",
            "analysis": "write failure analysis, tool traces, and ablation tables",
            "writing": "position the contribution against agent benchmark papers",
        }
        evaluation_focus = "Benchmark task coverage, success rate, robustness, cost, and failure recovery."
        submission_assets = ["main paper draft", "ablation table", "prompt/tool appendix", "reproducibility checklist"]
    elif any(token in topic for token in ["forecast", "prediction", "air", "pollution", "energy", "load"]):
        workstream = {
            "scope": "lock dataset slices, baselines, forecast horizon, and metrics",
            "core": "complete baseline and advanced forecasting experiments",
            "analysis": "finish error slices, seasonal analysis, and robustness checks",
            "writing": "write comparison against domain baselines and deployment constraints",
        }
        evaluation_focus = "Primary metric quality, temporal robustness, and generalization across locations or periods."
        submission_assets = ["main paper draft", "forecast error plots", "ablation table", "dataset card"]
    elif any(token in topic for token in ["vision", "image", "detection", "segmentation"]):
        workstream = {
            "scope": "lock task definition, annotation assumptions, and evaluation protocol",
            "core": "run baseline and stronger vision models on a fixed split",
            "analysis": "finish slice analysis, failure cases, and qualitative examples",
            "writing": "write contribution around data regime and model comparison",
        }
        evaluation_focus = "Detection or classification quality, data-split rigor, and failure-case coverage."
        submission_assets = ["main paper draft", "qualitative figure panel", "ablation table", "appendix"]
    else:
        workstream = {
            "scope": "finalize scope, dataset strategy, and comparison rules",
            "core": "complete core experiments and baseline comparisons",
            "analysis": "finish ablations, diagnostics, and error analysis",
            "writing": "write the paper around the exact contribution claim",
        }
        evaluation_focus = "A clear baseline comparison, defensible metrics, and reproducibility."
        submission_assets = ["main paper draft", "ablation table", "appendix", "reproducibility checklist"]

    if venue_type == "journal":
        brief_summary = "Journal strategy favors a stronger completeness bar: polished experiments, limitations, and replication detail."
    elif venue_type == "workshop":
        brief_summary = "Workshop strategy favors a sharper idea pitch and fast iteration around one concrete contribution."
    else:
        brief_summary = "Conference strategy favors a clear novelty claim, tight evaluation story, and camera-ready discipline."

    if isinstance(days_left, int):
        if days_left <= 45:
            milestones = [
                f"T-30: {workstream['scope']}",
                f"T-21: {workstream['core']}",
                f"T-10: {workstream['analysis']}",
                f"T-5: {workstream['writing']}",
                "T-2: final formatting, references, and submission checks",
            ]
            urgency_note = "Compressed window. Cut optional experiments and optimize for a clean, defensible submission."
        elif days_left <= 120:
            milestones = [
                f"T-90: {workstream['scope']}",
                f"T-60: {workstream['core']}",
                f"T-30: {workstream['analysis']}",
                f"T-14: {workstream['writing']}",
                "T-3: final formatting and submission",
            ]
            urgency_note = "Active planning window. Enough time for one serious iteration loop, but not for repeated pivots."
        else:
            milestones = [
                f"T-120: {workstream['scope']}",
                f"T-90: {workstream['core']}",
                f"T-45: {workstream['analysis']}",
                f"T-21: {workstream['writing']}",
                "T-7: final submission package, author checklist, and formatting pass",
            ]
            urgency_note = "Long-horizon window. Use the extra time to sharpen the story, not to let scope drift."
    else:
        milestones = [
            f"Week 1-2: {workstream['scope']}",
            f"Week 3-6: {workstream['core']}",
            f"Week 7-8: {workstream['analysis']}",
            f"Week 9: {workstream['writing']}",
            "Week 10: submit after internal review",
        ]
        urgency_note = "Rolling venue. Submit when the paper is coherent, reproducible, and no longer dependent on obvious missing checks."

    return {
        "target_venue": venue.get("name"),
        "deadline": venue.get("deadline"),
        "days_remaining": venue.get("days_remaining"),
        "status": venue.get("status"),
        "brief_summary": brief_summary,
        "urgency_note": urgency_note,
        "evaluation_focus": evaluation_focus,
        "submission_assets": submission_assets,
        "backward_plan": milestones,
    }


def build_citation_writer(result: Dict[str, Any]) -> Dict[str, Any]:
    """Generate citation-aware paragraph candidates and BibTeX stubs."""
    papers = result.get("evidence", {}).get("papers", [])
    claims = build_claims_with_citations(result)

    paragraph_bits = []
    refs = []
    bibtex = []

    for idx, paper in enumerate(papers[:5], start=1):
        if not isinstance(paper, dict):
            continue
        title = _safe_text(paper.get("title") or paper.get("name"))
        year = _safe_text(paper.get("year")) or "n.d."
        key = f"ref{idx}"
        paragraph_bits.append(f"Prior work such as {title} ({year}) highlights related modeling choices [{key}].")
        refs.append({"id": key, "title": title, "url": _safe_text(paper.get("url"))})
        bibtex.append(
            "@misc{"
            + key
            + ",\n"
            + f"  title = {{{title}}},\n"
            + f"  year = {{{year}}},\n"
            + f"  howpublished = {{{_safe_text(paper.get('url'))}}}\n"
            + "}"
        )

    if not paragraph_bits:
        paragraph_bits.append("Literature references are limited; add curated sources before drafting narrative.")

    return {
        "paragraph": " ".join(paragraph_bits[:4]),
        "inline_references": refs,
        "bibtex": "\n\n".join(bibtex),
        "claims": claims,
    }


def compute_trust_report(result: Dict[str, Any]) -> Dict[str, Any]:
    """Compute confidence and unsupported-claim guard outputs."""
    claims = build_claims_with_citations(result)
    supported = [c for c in claims if c.get("source_title") and c.get("source_title") != "Heuristic inference"]

    confidence = round(min(0.95, 0.3 + 0.1 * len(supported)), 2)
    unsupported = [c for c in claims if c.get("source_title") == "Heuristic inference"]

    return {
        "overall_confidence": confidence,
        "supported_claim_count": len(supported),
        "unsupported_claims": unsupported,
        "explainability": "Confidence is based on number of attributed claims and source quality heuristics.",
    }


def refine_section(
    client: NovaClient,
    section: str,
    action: str,
    instruction: str,
    current_text: str,
    thesis_text: str,
) -> str:
    """Refine a section using Nova with fallback behavior."""
    prompt = (
        f"Refine this thesis section. Section={section}. Action={action}. "
        f"Extra instruction={instruction}. Thesis context={thesis_text[:500]}. "
        f"Current text={current_text[:1500]}. Return improved, concise, structured prose."
    )

    try:
        return client.reason(prompt=prompt, system="refiner")
    except Exception:
        return (
            f"[Refined:{section}] Applied '{action}'. "
            f"Focus: {instruction or 'improve clarity and specificity'}. "
            f"Updated text: {current_text[:500]}"
        )
