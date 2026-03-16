"""Retrieval utilities for papers, datasets, and standards."""

import json
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen


class ResearchFetcher:
    """Fetches research evidence from public APIs with graceful fallback."""

    def __init__(self, timeout: int = 8) -> None:
        """Initialize fetcher with network timeout."""
        self.timeout = timeout
        self._url_ok_cache: Dict[str, bool] = {}

    def _get_json(self, url: str) -> Optional[dict]:
        """Fetch JSON from URL and return None on failure."""
        request = Request(
            url,
            headers={
                "User-Agent": "thesis-guard/0.1",
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception:
            return None

    def _get_text(self, url: str) -> Optional[str]:
        """Fetch text payload from URL and return None on failure."""
        request = Request(
            url,
            headers={
                "User-Agent": "thesis-guard/0.1",
                "Accept": "application/atom+xml,text/xml,*/*",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return response.read().decode("utf-8", errors="ignore")
        except Exception:
            return None

    def _is_http_url(self, url: str) -> bool:
        """Basic URL sanity check for http/https links."""
        try:
            parsed = urlsplit(str(url or "").strip())
            return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
        except Exception:
            return False

    def _url_reachable(self, url: str) -> bool:
        """Best-effort URL reachability check with tiny timeout budget.

        Treats 2xx/3xx as reachable. Also treats 401/403/405/429 as reachable
        since many sites block bots but the link still exists for users.
        """
        raw = str(url or "").strip()
        if not self._is_http_url(raw):
            return False
        if raw in self._url_ok_cache:
            return self._url_ok_cache[raw]

        def _probe(method: str) -> bool:
            request = Request(
                raw,
                headers={
                    "User-Agent": "thesis-guard/0.1",
                    "Accept": "text/html,application/json,*/*",
                    "Range": "bytes=0-64",
                },
                method=method,
            )
            try:
                with urlopen(request, timeout=min(5, self.timeout)) as response:
                    status = getattr(response, "status", 200) or 200
                    return 200 <= int(status) < 400
            except Exception as exc:
                code = getattr(exc, "code", None)
                return code in {401, 403, 405, 429}

        ok = _probe("HEAD") or _probe("GET")
        self._url_ok_cache[raw] = ok
        return ok

    def infer_topic(self, thesis_text: str) -> str:
        """Infer topic string from thesis text."""
        text = thesis_text.strip()
        if not text:
            return "machine learning thesis"
        line = text.splitlines()[0].strip()
        compact = re.sub(r"\s+", " ", line)
        return compact[:140]

    def topic_tokens(self, topic: str) -> Set[str]:
        """Tokenize topic into discriminative terms."""
        stop = {
            "the",
            "and",
            "for",
            "with",
            "using",
            "model",
            "models",
            "analysis",
            "study",
            "based",
            "approach",
            "method",
            "methods",
            "machine",
            "learning",
            "techniques",
            "simple",
            "levels",
            "thesis",
        }
        tokens = {
            tok
            for tok in re.findall(r"[a-zA-Z][a-zA-Z0-9.-]{2,}", topic.lower())
            if tok not in stop
        }
        return tokens

    def _domain_phrases(self, topic: str) -> List[str]:
        """Return generic phrases extracted from topic tokens."""
        tokens = [
            tok
            for tok in re.findall(r"[a-zA-Z][a-zA-Z0-9.-]{2,}", topic.lower())
            if tok not in {"the", "and", "for", "with", "using", "study", "analysis"}
        ]
        phrases: List[str] = []
        for i in range(len(tokens) - 1):
            phrases.append(f"{tokens[i]} {tokens[i+1]}")
        for i in range(len(tokens) - 2):
            phrases.append(f"{tokens[i]} {tokens[i+1]} {tokens[i+2]}")
        return phrases[:10]

    def domain_anchor_tokens(self, topic: str) -> Set[str]:
        """Return generic anchor tokens selected from topic terms."""
        tokens = [
            tok
            for tok in re.findall(r"[a-zA-Z][a-zA-Z0-9.-]{2,}", topic.lower())
            if tok
            not in {
                "the",
                "and",
                "for",
                "with",
                "using",
                "machine",
                "learning",
                "model",
            }
        ]
        # Prioritize longer, more specific terms.
        ranked = sorted(set(tokens), key=lambda t: (len(t), t), reverse=True)
        return set(ranked[:6])

    def _token_weight(self, token: str, topic: str) -> float:
        """Assign higher weight to more specific topic tokens."""
        t = token.lower()
        if t in {"learning", "machine", "model", "models", "analysis", "study"}:
            return 0.6
        if t in topic.lower():
            return 1.0 + min(1.2, len(t) / 8.0)
        return 1.0

    def _compute_relevance(
        self, topic_tokens: Set[str], title: str, summary: str, topic: str
    ) -> float:
        """Compute weighted relevance score between topic and paper text."""
        if not topic_tokens:
            return 0.0

        text = f"{title} {summary}".lower()
        title_text = title.lower()
        body_tokens = set(re.findall(r"[a-zA-Z][a-zA-Z0-9.-]{2,}", text))

        weighted_total = sum(self._token_weight(tok, topic) for tok in topic_tokens)
        weighted_overlap = sum(
            self._token_weight(tok, topic) for tok in topic_tokens if tok in body_tokens
        )
        weighted_title_overlap = sum(
            self._token_weight(tok, topic) for tok in topic_tokens if tok in title_text
        )

        recall = weighted_overlap / max(1e-6, weighted_total)
        title_bonus = weighted_title_overlap / max(1e-6, weighted_total)

        phrase_bonus = 0.0
        for phrase in self._domain_phrases(topic):
            if phrase in text:
                phrase_bonus += 0.035
            if phrase in title_text:
                phrase_bonus += 0.05

        score = min(1.0, 0.68 * recall + 0.22 * title_bonus + phrase_bonus)
        return round(score, 3)

    def search_papers(
        self,
        topic: str,
        limit: int = 20,
        min_relevant: int = 15,
    ) -> List[Dict[str, str]]:
        """Search papers and rank by topic relevance, then citations, then year.

        Returns up to `limit` papers. It attempts to provide at least `min_relevant`
        when enough relevant results are available online.
        """
        source_limit = max(limit, 30)
        papers: List[Dict[str, str]] = []

        papers.extend(self._search_semantic_scholar(topic, limit=source_limit))
        papers.extend(self._search_openalex(topic, limit=source_limit))
        papers.extend(self._search_arxiv(topic, limit=min(source_limit, 35)))

        deduped = []
        seen = set()
        for paper in papers:
            title = (paper.get("title") or "").strip()
            key = re.sub(r"\s+", " ", title.lower())
            if key and key not in seen:
                seen.add(key)
                deduped.append(paper)

        topic_tokens = self.topic_tokens(topic)
        anchor_tokens = self.domain_anchor_tokens(topic)
        for paper in deduped:
            rel = self._compute_relevance(
                topic_tokens=topic_tokens,
                title=str(paper.get("title") or ""),
                summary=str(paper.get("summary") or ""),
                topic=topic,
            )
            paper["relevance_score"] = rel
            text = f"{paper.get('title', '')} {paper.get('summary', '')}".lower()
            tokenized = set(re.findall(r"[a-zA-Z][a-zA-Z0-9.-]{2,}", text))
            paper["anchor_hit"] = (
                bool(anchor_tokens.intersection(tokenized)) if anchor_tokens else True
            )

        high_relevance = [
            p for p in deduped if float(p.get("relevance_score", 0.0)) >= 0.26
        ]
        medium_relevance = [
            p for p in deduped if float(p.get("relevance_score", 0.0)) >= 0.16
        ]

        ranked_pool = (
            high_relevance if len(high_relevance) >= min_relevant else medium_relevance
        )
        if not ranked_pool:
            ranked_pool = deduped

        # If domain anchors exist, prefer papers that hit those anchors.
        if anchor_tokens:
            anchored = [p for p in ranked_pool if bool(p.get("anchor_hit"))]
            if len(anchored) >= max(8, min_relevant // 2):
                ranked_pool = anchored

        def year_key(item: Dict[str, str]) -> int:
            raw = str(item.get("year") or "")
            return int(raw) if raw.isdigit() else 0

        def citation_key(item: Dict[str, str]) -> int:
            raw = str(item.get("citation_count") or "0")
            return int(raw) if raw.isdigit() else 0

        ranked = sorted(
            ranked_pool,
            key=lambda x: (
                float(x.get("relevance_score", 0.0)),
                citation_key(x),
                year_key(x),
            ),
            reverse=True,
        )

        selected = ranked[:limit]

        # Attach retrieval diagnostics to the first paper entry for lightweight downstream reporting.
        # Kept simple to avoid changing call signatures across the app.
        if selected:
            avg_rel = round(
                sum(float(p.get("relevance_score", 0.0)) for p in selected)
                / max(1, len(selected)),
                3,
            )
            selected[0]["_retrieval_stats"] = {
                "total_candidates": len(deduped),
                "ranked_pool": len(ranked_pool),
                "selected_count": len(selected),
                "average_relevance": avg_rel,
                "anchor_filter_active": bool(anchor_tokens),
            }

        return selected

    def _search_semantic_scholar(
        self, topic: str, limit: int = 20
    ) -> List[Dict[str, str]]:
        """Fetch papers from Semantic Scholar Graph API."""
        fields = "title,year,abstract,url,venue,citationCount"
        url = (
            "https://api.semanticscholar.org/graph/v1/paper/search?query="
            f"{quote(topic)}&limit={limit}&fields={fields}"
        )
        data = self._get_json(url)
        if not data or "data" not in data:
            return []

        papers = []
        for item in data.get("data", []):
            title = item.get("title") or "Untitled"
            abstract = (item.get("abstract") or "").strip()
            venue = item.get("venue") or "Unknown venue"
            citation_count = item.get("citationCount")
            cite_note = (
                f" | citations: {citation_count}" if citation_count is not None else ""
            )
            summary = f"{venue}{cite_note}"
            if abstract:
                summary = f"{summary}. {abstract[:280]}"

            papers.append(
                {
                    "title": title,
                    "year": str(item.get("year") or "N/A"),
                    "source": "Semantic Scholar",
                    "summary": summary,
                    "url": item.get("url") or "",
                    "citation_count": str(citation_count or 0),
                }
            )
        return papers

    def _search_openalex(self, topic: str, limit: int = 20) -> List[Dict[str, str]]:
        """Fetch papers from OpenAlex works endpoint."""
        url = (
            "https://api.openalex.org/works?search=" f"{quote(topic)}&per-page={limit}"
        )
        data = self._get_json(url)
        if not data or "results" not in data:
            return []

        papers = []
        for item in data.get("results", []):
            title = item.get("display_name") or "Untitled"
            year = item.get("publication_year") or "N/A"
            cited = item.get("cited_by_count") or 0
            summary = f"OpenAlex indexed work | citations: {cited}"
            url_value = item.get("doi") or item.get("id") or ""

            papers.append(
                {
                    "title": title,
                    "year": str(year),
                    "source": "OpenAlex",
                    "summary": summary,
                    "url": url_value,
                    "citation_count": str(cited),
                }
            )
        return papers

    def _search_arxiv(self, topic: str, limit: int = 20) -> List[Dict[str, str]]:
        """Fetch papers from arXiv API sorted by relevance."""
        url = (
            "http://export.arxiv.org/api/query?search_query=all:"
            f"{quote(topic)}&start=0&max_results={limit}&sortBy=relevance&sortOrder=descending"
        )
        xml_text = self._get_text(url)
        if not xml_text:
            return []

        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []

        ns = {"atom": "http://www.w3.org/2005/Atom"}
        papers = []
        for entry in root.findall("atom:entry", ns):
            title = (
                entry.findtext("atom:title", default="", namespaces=ns) or "Untitled"
            ).strip()
            summary_raw = (
                entry.findtext("atom:summary", default="", namespaces=ns) or ""
            )
            summary = re.sub(r"\s+", " ", summary_raw).strip()
            link = entry.findtext("atom:id", default="", namespaces=ns) or ""
            published = (
                entry.findtext("atom:published", default="", namespaces=ns) or ""
            )
            year = published[:4] if len(published) >= 4 else "N/A"

            papers.append(
                {
                    "title": title,
                    "year": str(year),
                    "source": "arXiv",
                    "summary": f"Preprint | {summary[:280]}",
                    "url": link,
                    "citation_count": "0",
                }
            )
        return papers

    def _search_data_gov_datasets(self, query: str, limit: int) -> List[Dict[str, str]]:
        """Search datasets from Data.gov CKAN API."""
        url = (
            "https://catalog.data.gov/api/3/action/package_search?q="
            f"{quote(query)}&rows={max(5, limit)}"
        )
        data = self._get_json(url)
        if not data or not data.get("success"):
            return []

        rows: List[Dict[str, str]] = []
        for item in data.get("result", {}).get("results", [])[:limit]:
            resources = item.get("resources", []) if isinstance(item, dict) else []
            resource_url = ""
            if isinstance(resources, list):
                for res in resources:
                    candidate = str(res.get("url") or "").strip() if isinstance(res, dict) else ""
                    if candidate.startswith("http"):
                        resource_url = candidate
                        break
            dataset_name = str(item.get("name") or "").strip()
            landing_url = (
                f"https://catalog.data.gov/dataset/{dataset_name}"
                if dataset_name
                else ""
            )
            rows.append(
                {
                    "name": item.get("title", "Untitled dataset"),
                    "source": "Data.gov",
                    "url": resource_url or landing_url,
                    "notes": (item.get("notes") or "")[:220],
                }
            )
        return rows

    def _search_huggingface_datasets(self, query: str, limit: int) -> List[Dict[str, str]]:
        """Search Hugging Face dataset hub."""
        url = f"https://huggingface.co/api/datasets?search={quote(query)}&limit={max(8, limit)}"
        data = self._get_json(url)
        if not isinstance(data, list):
            return []

        rows: List[Dict[str, str]] = []
        for item in data[:limit]:
            dataset_id = str(item.get("id") or "").strip()
            if not dataset_id:
                continue
            rows.append(
                {
                    "name": dataset_id,
                    "source": "Hugging Face Datasets",
                    "url": f"https://huggingface.co/datasets/{dataset_id}",
                    "notes": "Dataset hub entry",
                }
            )
        return rows

    def _search_openml_datasets(self, query: str, limit: int) -> List[Dict[str, str]]:
        """Search OpenML datasets via REST API and filter by query tokens."""
        url = "https://www.openml.org/api/v1/json/data/list/limit/200"
        data = self._get_json(url)
        dataset_nodes = (
            data.get("data", {}).get("dataset", [])
            if isinstance(data, dict)
            else []
        )
        if not isinstance(dataset_nodes, list):
            return []

        query_tokens = self.topic_tokens(query)
        rows: List[Dict[str, str]] = []
        for item in dataset_nodes:
            name = str(item.get("name") or "").strip()
            did = str(item.get("did") or "").strip()
            if not name:
                continue
            text = f"{name} {item.get('tag', '')}".lower()
            if query_tokens and not any(tok in text for tok in query_tokens):
                continue
            rows.append(
                {
                    "name": name,
                    "source": "OpenML",
                    "url": f"https://www.openml.org/d/{did}" if did else "https://www.openml.org/search?type=data",
                    "notes": f"OpenML dataset id: {did}" if did else "OpenML dataset",
                }
            )
            if len(rows) >= limit:
                break
        return rows

    def _search_zenodo_datasets(self, query: str, limit: int) -> List[Dict[str, str]]:
        """Search Zenodo datasets."""
        url = (
            "https://zenodo.org/api/records?q="
            f"{quote(query)}%20AND%20resource_type.type:dataset&size={max(8, limit)}"
        )
        data = self._get_json(url)
        hits = data.get("hits", {}).get("hits", []) if isinstance(data, dict) else []
        if not isinstance(hits, list):
            return []

        rows: List[Dict[str, str]] = []
        for item in hits[:limit]:
            metadata = item.get("metadata", {}) if isinstance(item, dict) else {}
            title = str(metadata.get("title") or "").strip()
            if not title:
                continue
            rows.append(
                {
                    "name": title,
                    "source": "Zenodo",
                    "url": str(item.get("links", {}).get("html") or ""),
                    "notes": "Research data repository dataset",
                }
            )
        return rows

    def _search_paperswithcode_datasets(
        self, query: str, limit: int
    ) -> List[Dict[str, str]]:
        """Search Papers With Code datasets API."""
        url = f"https://paperswithcode.com/api/v1/datasets/?q={quote(query)}&page_size={max(8, limit)}"
        data = self._get_json(url)
        results = data.get("results", []) if isinstance(data, dict) else []
        if not isinstance(results, list):
            return []

        rows: List[Dict[str, str]] = []
        for item in results[:limit]:
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            page_url = str(item.get("url") or "").strip()
            if page_url and page_url.startswith("/"):
                page_url = f"https://paperswithcode.com{page_url}"
            rows.append(
                {
                    "name": name,
                    "source": "Papers With Code",
                    "url": page_url,
                    "notes": "Dataset returned by Papers With Code API.",
                }
            )
        return rows

    def _search_kaggle_datasets(self, query: str, limit: int) -> List[Dict[str, str]]:
        """Search Kaggle datasets page and parse dataset links."""
        url = f"https://www.kaggle.com/datasets?search={quote(query)}"
        html = self._get_text(url)
        if not html:
            return []

        matches = re.findall(r'href="(/datasets/[^"#?]+)"', html)
        rows: List[Dict[str, str]] = []
        seen = set()
        for path in matches:
            if path in seen:
                continue
            seen.add(path)
            parts = [p for p in path.split("/") if p]
            if len(parts) < 3:
                continue
            slug = parts[-1].replace("-", " ").strip()
            rows.append(
                {
                    "name": slug.title() or "Kaggle Dataset",
                    "source": "Kaggle",
                    "url": f"https://www.kaggle.com{path}",
                    "notes": "Dataset returned by Kaggle keyword search.",
                }
            )
            if len(rows) >= limit:
                break
        return rows

    def _search_uci_datasets(self, query: str, limit: int) -> List[Dict[str, str]]:
        """Search UCI datasets page and parse dataset links."""
        url = f"https://archive.ics.uci.edu/datasets?search={quote(query)}"
        html = self._get_text(url)
        if not html:
            return []

        pairs = re.findall(r'href="(/dataset/[^"]+)"[^>]*>([^<]+)</a>', html)
        rows: List[Dict[str, str]] = []
        seen = set()
        for path, text in pairs:
            name = re.sub(r"\s+", " ", text).strip()
            if not name:
                continue
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "name": name,
                    "source": "UCI Machine Learning Repository",
                    "url": f"https://archive.ics.uci.edu{path}",
                    "notes": "Dataset returned by UCI keyword search.",
                }
            )
            if len(rows) >= limit:
                break
        return rows

    def _search_kaggle_links(self, query: str, limit: int) -> List[Dict[str, str]]:
        """Return Kaggle search links for discovery (public fallback path)."""
        del query, limit
        return [
            {
                "name": "Kaggle Dataset Search",
                "source": "Kaggle",
                "url": "https://www.kaggle.com/datasets/",
                "notes": "Dataset discovery hub.",
            }
        ]

    def _search_university_dataset_links(self, query: str, limit: int) -> List[Dict[str, str]]:
        """Return common academic dataset hub search links."""
        del query, limit
        return [
            {
                "name": "UCI Dataset Search",
                "source": "UCI Machine Learning Repository",
                "url": "https://archive.ics.uci.edu/datasets",
                "notes": "University-hosted ML dataset catalog.",
            },
            {
                "name": "Papers With Code Dataset Search",
                "source": "Papers With Code",
                "url": "https://paperswithcode.com/datasets",
                "notes": "Datasets and benchmark tasks.",
            },
            {
                "name": "Google Dataset Search",
                "source": "Google Dataset Search",
                "url": "https://datasetsearch.research.google.com/",
                "notes": "Cross-repository dataset discovery.",
            },
            {
                "name": "OpenML Dataset Search",
                "source": "OpenML",
                "url": "https://www.openml.org/search?type=data",
                "notes": "Open benchmark dataset catalog.",
            },
            {
                "name": "Hugging Face Dataset Hub",
                "source": "Hugging Face Datasets",
                "url": "https://huggingface.co/datasets",
                "notes": "Public dataset hub.",
            },
            {
                "name": "Data.gov Dataset Catalog",
                "source": "Data.gov",
                "url": "https://catalog.data.gov/dataset",
                "notes": "US government open dataset portal.",
            },
        ]

    def search_dataset_hubs(
        self, topic: str, limit: int = 6, queries: Optional[List[str]] = None
    ) -> List[Dict[str, str]]:
        """Return curated dataset discovery hubs (not concrete datasets)."""
        query = ""
        for q in [topic] + (queries or []):
            cleaned = str(q or "").strip()
            if cleaned:
                query = cleaned
                break
        encoded = quote(query)
        tokens = self.topic_tokens(query)
        candidates: List[Dict[str, str]] = [
            {
                "name": "Google Dataset Search",
                "source": "Google Dataset Search",
                "url": f"https://datasetsearch.research.google.com/search?query={encoded}",
                "notes": f"Reliable keyword search for: {query}",
            },
            {
                "name": "Papers With Code Dataset Search",
                "source": "Papers With Code",
                "url": f"https://paperswithcode.com/datasets?q={encoded}",
                "notes": f"Benchmark and task-oriented search for: {query}",
            },
            {
                "name": "Hugging Face Dataset Hub",
                "source": "Hugging Face Datasets",
                "url": f"https://huggingface.co/datasets?search={encoded}",
                "notes": f"Public dataset hub search for: {query}",
            },
            {
                "name": "OpenML Dataset Search",
                "source": "OpenML",
                "url": f"https://www.openml.org/search?type=data&sort=runs&id=0&status=active&q={encoded}",
                "notes": f"Benchmark dataset search for: {query}",
            },
            {
                "name": "Kaggle Dataset Search",
                "source": "Kaggle",
                "url": f"https://www.kaggle.com/datasets?search={encoded}",
                "notes": f"Community dataset search for: {query}",
            },
            {
                "name": "UCI Dataset Search",
                "source": "UCI Machine Learning Repository",
                "url": "https://archive.ics.uci.edu/datasets",
                "notes": "Browse university-hosted ML datasets.",
            },
            {
                "name": "Zenodo Dataset Search",
                "source": "Zenodo",
                "url": f"https://zenodo.org/search?page=1&size=20&q={encoded}",
                "notes": f"Research repository search for: {query}",
            },
            {
                "name": "Data.gov Dataset Catalog",
                "source": "Data.gov",
                "url": f"https://catalog.data.gov/dataset/?q={encoded}",
                "notes": f"US government open data search for: {query}",
            },
        ]

        env_tokens = {
            "environment",
            "environmental",
            "climate",
            "weather",
            "air",
            "water",
            "pollution",
            "emissions",
            "ecology",
            "wildfire",
            "sustainability",
        }
        energy_tokens = {
            "energy",
            "power",
            "electricity",
            "grid",
            "solar",
            "wind",
            "battery",
            "load",
            "renewable",
            "nrel",
        }
        construction_tokens = {
            "construction",
            "building",
            "buildings",
            "infrastructure",
            "housing",
            "transportation",
            "traffic",
            "urban",
            "city",
            "road",
            "roads",
        }
        government_tokens = {
            "government",
            "public",
            "policy",
            "regulation",
            "federal",
            "state",
            "municipal",
            "civic",
        }

        if tokens.intersection(env_tokens):
            candidates.extend(
                [
                    {
                        "name": "EPA Envirofacts",
                        "source": "US EPA",
                        "url": "https://www.epa.gov/enviro/envirofacts-data-service-api",
                        "notes": "US environmental and pollution datasets.",
                    },
                    {
                        "name": "NOAA Climate Data",
                        "source": "NOAA",
                        "url": "https://www.ncei.noaa.gov/cdo-web/search",
                        "notes": "Weather and climate records.",
                    },
                    {
                        "name": "USGS Data Catalog",
                        "source": "USGS",
                        "url": "https://data.usgs.gov/datacatalog/",
                        "notes": "Earth, water, land, and geospatial datasets.",
                    },
                ]
            )

        if tokens.intersection(energy_tokens):
            candidates.extend(
                [
                    {
                        "name": "NREL Open Data",
                        "source": "NREL",
                        "url": "https://data.nrel.gov/",
                        "notes": "US renewable energy and grid datasets.",
                    },
                    {
                        "name": "DOE Open Data",
                        "source": "US Department of Energy",
                        "url": "https://www.energy.gov/data/open-energy-data",
                        "notes": "US Department of Energy open data resources.",
                    },
                    {
                        "name": "EIA Data",
                        "source": "US Energy Information Administration",
                        "url": "https://www.eia.gov/opendata/",
                        "notes": "Energy production, consumption, and market data.",
                    },
                ]
            )

        if tokens.intersection(construction_tokens):
            candidates.extend(
                [
                    {
                        "name": "HUD User Datasets",
                        "source": "US HUD",
                        "url": "https://www.huduser.gov/portal/datasets.html",
                        "notes": "Housing, community, and urban development datasets.",
                    },
                    {
                        "name": "Bureau of Transportation Statistics",
                        "source": "US BTS",
                        "url": "https://data.bts.gov/",
                        "notes": "Transportation and infrastructure datasets.",
                    },
                    {
                        "name": "Census Bureau Data",
                        "source": "US Census Bureau",
                        "url": "https://data.census.gov/",
                        "notes": "Population, housing, and business datasets.",
                    },
                ]
            )

        if tokens.intersection(government_tokens):
            candidates.extend(
                [
                    {
                        "name": "USAspending Data",
                        "source": "USAspending",
                        "url": "https://www.usaspending.gov/download_center/custom_account_data",
                        "notes": "US government spending and award data.",
                    },
                    {
                        "name": "Federal Reserve Data (FRED)",
                        "source": "Federal Reserve Bank of St. Louis",
                        "url": "https://fred.stlouisfed.org/",
                        "notes": "Public economic and policy-relevant time series.",
                    },
                ]
            )

        deduped: List[Dict[str, str]] = []
        seen = set()
        for row in candidates:
            url = str(row.get("url") or "").strip()
            if not url or url in seen:
                continue
            seen.add(url)
            deduped.append(row)
        return deduped[:limit]

    def search_datasets(
        self, topic: str, limit: int = 5, queries: Optional[List[str]] = None
    ) -> List[Dict[str, str]]:
        """Search concrete datasets across public dataset APIs/hubs."""
        query_list: List[str] = [topic]
        for query in queries or []:
            cleaned = str(query or "").strip()
            if cleaned and cleaned.lower() not in {q.lower() for q in query_list}:
                query_list.append(cleaned)
            if len(query_list) >= 6:
                break

        per_source_limit = max(4, limit)
        candidates: List[Dict[str, str]] = []
        for query in query_list:
            candidates.extend(self._search_data_gov_datasets(query, per_source_limit))
            candidates.extend(self._search_huggingface_datasets(query, per_source_limit))
            candidates.extend(self._search_openml_datasets(query, per_source_limit))
            candidates.extend(self._search_zenodo_datasets(query, per_source_limit))
            candidates.extend(self._search_paperswithcode_datasets(query, per_source_limit))

        deduped: List[Dict[str, str]] = []
        seen = set()
        for row in candidates:
            name = str(row.get("name") or "").strip()
            if not name:
                continue
            key = re.sub(r"\s+", " ", name.lower())
            if key in seen:
                continue
            seen.add(key)
            deduped.append(row)

        topic_tokens = self.topic_tokens(topic)
        for row in deduped:
            rel = self._compute_relevance(
                topic_tokens=topic_tokens,
                title=str(row.get("name") or ""),
                summary=str(row.get("notes") or ""),
                topic=topic,
            )
            row["relevance_score"] = rel
            row["url_verified"] = self._is_http_url(str(row.get("url") or ""))

        verified = [row for row in deduped if bool(row.get("url_verified"))]

        ranked = sorted(
            verified,
            key=lambda x: (
                float(x.get("relevance_score", 0.0)),
                len(str(x.get("url") or "")),
            ),
            reverse=True,
        )

        selected = ranked[:limit]
        if selected:
            return selected

        return []

    def search_standards(self, topic: str, limit: int = 5) -> List[Dict[str, str]]:
        """Return generic standards/regulatory references without topic hardcoding."""
        _ = topic

        standards = [
            {
                "name": "NIST AI Risk Management Framework (AI RMF 1.0)",
                "source": "NIST",
                "url": "https://www.nist.gov/itl/ai-risk-management-framework",
            },
            {
                "name": "ISO/IEC 23894 AI Risk Management Guidance",
                "source": "ISO",
                "url": "https://www.iso.org/standard/77304.html",
            },
            {
                "name": "OECD AI Principles",
                "source": "OECD",
                "url": "https://oecd.ai/en/ai-principles",
            },
            {
                "name": "UNESCO Recommendation on the Ethics of AI",
                "source": "UNESCO",
                "url": "https://www.unesco.org/en/artificial-intelligence/recommendation-ethics",
            },
            {
                "name": "ISO/IEC 27001 Information Security Management",
                "source": "ISO",
                "url": "https://www.iso.org/isoiec-27001-information-security.html",
            },
        ]

        return standards[:limit]

    def build_gap_hypotheses(
        self,
        topic: str,
        papers: List[Dict[str, str]],
        datasets: List[Dict[str, str]],
    ) -> List[str]:
        """Derive simple research gap hypotheses from retrieved evidence."""
        combined = " ".join(
            [topic]
            + [paper.get("title", "") for paper in papers]
            + [paper.get("summary", "") for paper in papers]
        ).lower()

        gaps = []
        if "real-time" not in combined and "realtime" not in combined:
            gaps.append(
                "Limited evidence on real-time deployment and latency constraints."
            )
        if "fair" not in combined and "bias" not in combined:
            gaps.append("Fairness and bias impact is underreported in similar work.")
        if "explain" not in combined:
            gaps.append("Model explainability and trust calibration are often missing.")
        weak_dataset_evidence = True
        for row in datasets:
            source = str(row.get("source") or "").lower()
            name = str(row.get("name") or "").lower()
            notes = str(row.get("notes") or "").lower()
            if source in {"data.gov", "hugging face datasets", "openml", "zenodo"}:
                weak_dataset_evidence = False
                break
            if "search:" not in name and "search results" not in notes:
                weak_dataset_evidence = False
                break

        if not datasets or weak_dataset_evidence:
            gaps.append(
                "Public benchmark datasets appear fragmented or hard to access."
            )

        return gaps[:4]
