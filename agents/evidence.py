"""Evidence agent for practical literature, dataset, and standards retrieval."""

import re
from typing import Dict, List, Optional

from agents.dataset_interpreter import DatasetInterpretationAgent
from nova.client import NovaClient
from utils.research_fetcher import ResearchFetcher


class EvidenceAgent:
    """Builds an evidence pack from external research sources."""

    def __init__(self, client: Optional[NovaClient] = None) -> None:
        """Initialize with optional Nova client for synthesis."""
        self.client = client
        self.fetcher = ResearchFetcher()
        self.dataset_interpreter = DatasetInterpretationAgent()

    def analyze(
        self,
        thesis_text: str,
        user_inputs: Optional[Dict[str, List[Dict[str, str]]]] = None,
    ) -> Dict[str, object]:
        """Retrieve and synthesize practical evidence for the thesis topic."""
        topic = self.fetcher.infer_topic(thesis_text)

        paper_queries = self._expand_queries(topic)
        papers = self._search_papers_multi_query(queries=paper_queries, limit=20)
        if not papers:
            papers = [
                {
                    "title": "No relevant live papers retrieved",
                    "year": "N/A",
                    "source": "fallback",
                    "summary": (
                        "No relevant papers were returned from online sources. "
                        "Try refining the topic or checking network/API access."
                    ),
                    "url": "",
                    "citation_count": "0",
                    "relevance_score": 0.0,
                }
            ]

        dataset_queries = self._expand_dataset_queries(topic)
        datasets = self.fetcher.search_datasets(topic=topic, limit=8, queries=dataset_queries)
        dataset_hubs = self.fetcher.search_dataset_hubs(topic=topic, limit=6, queries=dataset_queries)
        dataset_interpretation = self.dataset_interpreter.analyze(
            thesis_text=thesis_text,
            topic=topic,
            datasets=datasets,
        )
        datasets = list(dataset_interpretation.get("datasets", []))
        if not datasets:
            datasets = self._build_dataset_fallbacks(
                topic=topic,
                dataset_hubs=dataset_hubs,
                prefers_benchmarks=bool(dataset_interpretation.get("prefers_benchmarks")),
            )
        standards = self.fetcher.search_standards(topic=topic, limit=5)

        user_inputs = user_inputs or {}
        papers = self._merge_entries(
            live_rows=papers,
            user_rows=user_inputs.get("papers", []),
            name_keys=["title", "name"],
            default_source="User Added",
            default_name_field="title",
        )
        datasets = self._merge_entries(
            live_rows=datasets,
            user_rows=user_inputs.get("datasets", []),
            name_keys=["name", "title"],
            default_source="User Added",
            default_name_field="name",
        )
        standards = self._merge_entries(
            live_rows=standards,
            user_rows=user_inputs.get("standards", []),
            name_keys=["name", "title"],
            default_source="User Added",
            default_name_field="name",
        )

        gaps = self.fetcher.build_gap_hypotheses(topic=topic, papers=papers, datasets=datasets)

        benchmark_snapshot = self._build_benchmark_snapshot(papers)
        state_of_art = self._build_state_of_art(topic=topic, papers=papers, gaps=gaps)
        retrieval_stats = {}
        if papers and isinstance(papers[0], dict):
            retrieval_stats = dict(papers[0].get("_retrieval_stats", {}))
        for paper in papers:
            if isinstance(paper, dict) and "_retrieval_stats" in paper:
                paper.pop("_retrieval_stats", None)

        retrieval_note = (
            "Showing the most relevant papers available online for this topic. "
            "Target range is 15-20 when enough relevant papers are found."
        )

        return {
            "topic": topic,
            "paper_queries": paper_queries,
            "dataset_queries": dataset_queries,
            "retrieval_note": retrieval_note,
            "paper_retrieval_stats": retrieval_stats,
            "state_of_art_summary": state_of_art,
            "papers": papers[:20],
            "datasets": datasets,
            "dataset_interpretation": dataset_interpretation,
            "dataset_hubs": dataset_hubs,
            "standards": standards,
            "benchmark_snapshot": benchmark_snapshot,
            "gap_hypotheses": gaps,
        }

    def _expand_queries(self, topic: str) -> List[str]:
        """Create query variants for paper retrieval."""
        if self.client is not None:
            prompt = (
                "Generate exactly 8 scholarly search queries for literature retrieval. "
                "Return one query per line, no numbering. "
                "Mix styles: keyword, phrase, and boolean OR/AND where appropriate. "
                "Keep each query concise and specific to this topic: "
                f"{topic}"
            )
            try:
                response = self.client.reason(prompt=prompt, system="paper_query_generator")
                queries = []
                for raw in response.splitlines():
                    line = re.sub(r"^[\-\d\.)\s]+", "", raw).strip()
                    if len(line) > 6 and line.lower() not in {q.lower() for q in queries}:
                        queries.append(line)
                if queries:
                    return queries[:8]
            except Exception:
                pass

        tokens = [
            tok
            for tok in re.findall(r"[a-zA-Z][a-zA-Z0-9.-]{2,}", topic.lower())
            if tok not in {"for", "with", "using", "and", "the", "this", "study", "analysis"}
        ]
        compact = " ".join(tokens[:8]).strip() or topic
        return [
            topic,
            compact,
            f'"{compact}"',
            f"{compact} related work",
        ][:8]

    def _expand_dataset_queries(self, topic: str) -> List[str]:
        """Create query variants for dataset discovery across common dataset hubs."""
        if self.client is not None:
            prompt = (
                "Generate exactly 8 dataset search queries for discovery across Kaggle, UCI, "
                "university repositories, Hugging Face Datasets, OpenML, and Data.gov. "
                "Return one query per line, no numbering. "
                "Mix styles: direct benchmark phrasing, dataset-centric phrases, and short keyword forms. "
                "Keep each query concise and specific to this topic: "
                f"{topic}"
            )
            try:
                response = self.client.reason(
                    prompt=prompt, system="dataset_query_generator"
                )
                queries: List[str] = []
                for raw in response.splitlines():
                    line = re.sub(r"^[\-\d\.)\s]+", "", raw).strip()
                    if len(line) > 4 and line.lower() not in {q.lower() for q in queries}:
                        queries.append(line)
                if queries:
                    return queries[:8]
            except Exception:
                pass

        tokens = [
            tok
            for tok in re.findall(r"[a-zA-Z][a-zA-Z0-9.-]{2,}", topic.lower())
            if tok
            not in {"for", "with", "using", "and", "the", "this", "study", "analysis"}
        ]
        compact = " ".join(tokens[:6]).strip() or topic
        return [
            topic,
            f"{compact} dataset",
            f"{compact} benchmark dataset",
            f"{compact} kaggle dataset",
            f"{compact} uci dataset",
            f"{compact} university dataset",
            f"{compact} openml dataset",
            f"{compact} hugging face dataset",
        ][:8]

    def _search_papers_multi_query(self, queries: List[str], limit: int) -> List[Dict[str, str]]:
        """Search papers across query variants and keep relevance-ranked set."""
        merged: List[Dict[str, str]] = []
        seen = set()

        for query in queries:
            batch = self.fetcher.search_papers(topic=query, limit=limit, min_relevant=15)
            for paper in batch:
                title = (paper.get("title") or "").strip()
                key = title.lower()
                if not key or key in seen:
                    continue
                seen.add(key)
                merged.append(paper)

        def rel_key(item: Dict[str, str]) -> float:
            try:
                return float(item.get("relevance_score", 0.0))
            except Exception:
                return 0.0

        def citation_key(item: Dict[str, str]) -> int:
            cited = str(item.get("citation_count") or "0")
            return int(cited) if cited.isdigit() else 0

        def year_key(item: Dict[str, str]) -> int:
            year = str(item.get("year") or "")
            return int(year) if year.isdigit() else 0

        ranked = sorted(merged, key=lambda x: (rel_key(x), citation_key(x), year_key(x)), reverse=True)
        ranked = self._llm_rerank_papers(topic=queries[0] if queries else "", papers=ranked, limit=limit)

        return ranked[:limit]


    def _llm_rerank_papers(self, topic: str, papers: List[Dict[str, str]], limit: int) -> List[Dict[str, str]]:
        """Use LLM to rerank top paper candidates by topical relevance."""
        if self.client is None or not papers:
            return papers

        candidates = papers[: max(limit * 2, 30)]
        lines = []
        for idx, paper in enumerate(candidates):
            title = str(paper.get("title") or "")
            year = str(paper.get("year") or "")
            cited = str(paper.get("citation_count") or "0")
            summary = str(paper.get("summary") or "")[:180]
            lines.append(f"[{idx}] {title} | {year} | cites={cited} | {summary}")

        prompt = (
            "Rerank the following paper candidates by relevance to the topic. "
            "Return only a comma-separated list of candidate indices in best-first order. "
            f"Topic: {topic}\nCandidates:\n" + "\n".join(lines)
        )

        try:
            response = self.client.reason(prompt=prompt, system="paper_reranker")
        except Exception:
            return papers

        order = []
        for token in re.findall(r"\d+", response):
            idx = int(token)
            if 0 <= idx < len(candidates) and idx not in order:
                order.append(idx)

        if not order:
            return papers

        reranked = [candidates[idx] for idx in order]
        seen_titles = {str(p.get("title") or "").strip().lower() for p in reranked}
        for paper in papers:
            key = str(paper.get("title") or "").strip().lower()
            if key and key not in seen_titles:
                reranked.append(paper)

        return reranked

    def _merge_entries(
        self,
        live_rows: List[Dict[str, str]],
        user_rows: List[Dict[str, str]],
        name_keys: List[str],
        default_source: str,
        default_name_field: str,
    ) -> List[Dict[str, str]]:
        """Merge user-provided rows with live retrieval rows, de-duplicated by name."""
        merged: List[Dict[str, str]] = []
        seen = set()

        def find_name(row: Dict[str, str]) -> str:
            for key in name_keys:
                value = row.get(key)
                if value:
                    return str(value)
            return ""

        for row in live_rows + user_rows:
            name = find_name(row).strip()
            if not name:
                continue

            key = name.lower()
            if key in seen:
                continue
            seen.add(key)

            normalized = dict(row)
            if default_name_field not in normalized:
                normalized[default_name_field] = name
            if "source" not in normalized or not normalized.get("source"):
                normalized["source"] = default_source
            if "relevance_score" not in normalized:
                normalized["relevance_score"] = 1.0 if normalized.get("source") == "User Added" else 0.0

            merged.append(normalized)

        def rel_key(item: Dict[str, str]) -> float:
            try:
                return float(item.get("relevance_score", 0.0))
            except Exception:
                return 0.0

        def citation_key(item: Dict[str, str]) -> int:
            cited = str(item.get("citation_count") or "0")
            return int(cited) if cited.isdigit() else 0

        def year_key(item: Dict[str, str]) -> int:
            year = str(item.get("year") or "")
            return int(year) if year.isdigit() else 0

        return sorted(merged, key=lambda x: (rel_key(x), citation_key(x), year_key(x)), reverse=True)

    def _build_dataset_fallbacks(
        self,
        topic: str,
        dataset_hubs: List[Dict[str, str]],
        prefers_benchmarks: bool = False,
    ) -> List[Dict[str, str]]:
        """Return fallback dataset leads when live retrieval finds nothing."""
        compact = " ".join(
            tok
            for tok in re.findall(r"[a-zA-Z][a-zA-Z0-9.-]{2,}", topic)
            if tok.lower() not in {"for", "with", "using", "and", "the", "this", "study", "analysis"}
        ).strip()
        compact = " ".join(compact.split()[:6]).strip()
        label = compact or topic or "research topic"

        leads: List[Dict[str, str]] = []
        if prefers_benchmarks:
            leads.extend(
                [
                    {
                        "name": "Papers With Code benchmark tasks",
                        "source": "fallback",
                        "url": "https://paperswithcode.com/datasets",
                        "notes": f"No concrete datasets passed interpretation. Search benchmark tasks for: {label}.",
                        "relevance_score": 0.35,
                        "url_verified": True,
                    },
                    {
                        "name": "Hugging Face benchmark and instruction datasets",
                        "source": "fallback",
                        "url": "https://huggingface.co/datasets",
                        "notes": f"Search benchmark or instruction-style datasets for: {label}.",
                        "relevance_score": 0.3,
                        "url_verified": True,
                    },
                    {
                        "name": "OpenML benchmark search",
                        "source": "fallback",
                        "url": "https://www.openml.org/search?type=data",
                        "notes": f"Search benchmark datasets related to: {label}.",
                        "relevance_score": 0.25,
                        "url_verified": True,
                    },
                ]
            )
        else:
            leads.extend(
                [
                    {
                        "name": f"{label} benchmark datasets",
                        "source": "fallback",
                        "url": "https://paperswithcode.com/datasets",
                        "notes": "Fallback dataset lead. Start with benchmark datasets related to the topic keywords.",
                        "relevance_score": 0.35,
                        "url_verified": True,
                    },
                    {
                        "name": f"{label} datasets on Hugging Face",
                        "source": "fallback",
                        "url": "https://huggingface.co/datasets",
                        "notes": "Fallback dataset lead. Search the Hugging Face dataset hub with the topic keywords.",
                        "relevance_score": 0.3,
                        "url_verified": True,
                    },
                    {
                        "name": f"{label} datasets on OpenML",
                        "source": "fallback",
                        "url": "https://www.openml.org/search?type=data",
                        "notes": "Fallback dataset lead. Use topic keywords to identify candidate benchmark datasets.",
                        "relevance_score": 0.25,
                        "url_verified": True,
                    },
                ]
            )

        for hub in dataset_hubs[:4]:
            name = str(hub.get("name") or "").strip()
            url = str(hub.get("url") or "").strip()
            if not name or not url:
                continue
            leads.append(
                {
                    "name": name,
                    "source": str(hub.get("source") or "fallback"),
                    "url": url,
                    "notes": str(hub.get("notes") or "Fallback dataset discovery lead."),
                    "relevance_score": 0.2,
                    "url_verified": True,
                }
            )

        deduped: List[Dict[str, str]] = []
        seen = set()
        for row in leads:
            key = str(row.get("name") or "").strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(row)
        return deduped[:5]

    def _build_benchmark_snapshot(self, papers: List[Dict[str, str]]) -> List[str]:
        """Create simple benchmark hints from paper summaries."""
        snapshots = []
        for paper in papers[:5]:
            title = paper.get("title", paper.get("name", "Untitled"))
            summary = paper.get("summary", paper.get("notes", ""))
            snapshots.append(f"{title}: {summary[:140]}")

        if not snapshots:
            snapshots.append("No benchmark evidence retrieved from live sources.")
        return snapshots

    def _build_state_of_art(self, topic: str, papers: List[Dict[str, str]], gaps: List[str]) -> str:
        """Generate concise SoTA summary; use Nova when available."""
        if not papers:
            return "No live evidence available yet; run retrieval again or broaden query."

        top_titles = "; ".join([p.get("title", p.get("name", "")) for p in papers[:6]])
        prompt = (
            "Summarize current state-of-the-art in 5 concise sentences for this topic: "
            f"{topic}. Use this evidence list: {top_titles}. "
            f"Highlight likely gaps: {', '.join(gaps)}"
        )

        if self.client is None:
            return (
                f"Recent work on '{topic}' spans multiple methods and evaluation setups. "
                "Benchmark comparability appears limited due to heterogeneous datasets. "
                f"Likely open gaps include: {', '.join(gaps[:2])}."
            )

        try:
            return self.client.reason(prompt=prompt, system="research_summarizer")
        except Exception:
            return (
                f"Recent work on '{topic}' spans multiple methods and evaluation setups. "
                "Benchmark comparability appears limited due to heterogeneous datasets. "
                f"Likely open gaps include: {', '.join(gaps[:2])}."
            )
