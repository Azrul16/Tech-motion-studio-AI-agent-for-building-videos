"""Research provider interface for TechMotion Studio V2"""
import json
import hashlib
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
import ipaddress

import httpx

from ..config import settings

logger = logging.getLogger(__name__)


@dataclass
class ResearchSource:
    id: str
    title: str
    url: str
    publisher: Optional[str] = None
    date: Optional[str] = None
    fetched_at: str = ""
    content_hash: str = ""
    excerpt: str = ""
    relevance_score: float = 0.0

    def __post_init__(self):
        if not self.fetched_at:
            self.fetched_at = datetime.utcnow().isoformat()


@dataclass
class EvidenceRecord:
    claim_id: str
    source_ids: List[str]
    supports: bool
    excerpt: str
    notes: Optional[str] = None


class ResearchProvider(ABC):
    """Abstract base class for research providers"""

    @abstractmethod
    async def search(self, query: str, max_results: int = 10) -> List[ResearchSource]:
        """Search for sources matching query"""
        pass

    @abstractmethod
    async def fetch_content(self, url: str) -> Optional[str]:
        """Fetch full content from URL"""
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name"""
        pass


class SecurityValidator:
    """Validate URLs to prevent SSRF and other attacks"""

    BLOCKED_IP_RANGES = [
        ipaddress.ip_network("127.0.0.0/8"),      # Loopback
        ipaddress.ip_network("10.0.0.0/8"),       # Private
        ipaddress.ip_network("172.16.0.0/12"),    # Private
        ipaddress.ip_network("192.168.0.0/16"),   # Private
        ipaddress.ip_network("169.254.0.0/16"),   # Link-local
        ipaddress.ip_network("::1/128"),          # IPv6 loopback
        ipaddress.ip_network("fc00::/7"),         # IPv6 private
        ipaddress.ip_network("fe80::/10"),        # IPv6 link-local
    ]

    ALLOWED_SCHEMES = {"http", "https"}
    MAX_BODY_SIZE = 10 * 1024 * 1024  # 10 MB
    TIMEOUT = 30.0

    @classmethod
    def validate_url(cls, url: str) -> tuple[bool, str]:
        """Validate URL for safety"""
        try:
            parsed = urlparse(url)
        except Exception as e:
            return False, f"Invalid URL: {e}"

        # Check scheme
        if parsed.scheme not in cls.ALLOWED_SCHEMES:
            return False, f"Scheme not allowed: {parsed.scheme}"

        # Check hostname
        if not parsed.hostname:
            return False, "No hostname"

        # Block localhost and private IPs
        try:
            # Resolve hostname to check IP
            import socket
            ips = socket.getaddrinfo(parsed.hostname, None)
            for _, _, _, _, sockaddr in ips:
                ip = ipaddress.ip_address(sockaddr[0])
                for blocked in cls.BLOCKED_IP_RANGES:
                    if ip in blocked:
                        return False, f"Blocked IP range: {ip}"
        except Exception:
            # If we can't resolve, allow but log warning
            logger.warning(f"Could not resolve {parsed.hostname} for IP validation")

        return True, "OK"

    @classmethod
    async def safe_fetch(cls, client: httpx.AsyncClient, url: str) -> Optional[str]:
        """Safely fetch URL with validation and limits"""
        valid, reason = cls.validate_url(url)
        if not valid:
            logger.warning(f"URL blocked: {url} - {reason}")
            return None

        try:
            response = await client.get(
                url,
                timeout=cls.TIMEOUT,
                follow_redirects=True,
                headers={"User-Agent": "TechMotionStudio/0.1 Research Bot"},
            )
            response.raise_for_status()

            # Check content length
            content_length = response.headers.get("content-length")
            if content_length and int(content_length) > cls.MAX_BODY_SIZE:
                logger.warning(f"Content too large: {url}")
                return None

            # Read with limit
            content = ""
            async for chunk in response.aiter_text():
                content += chunk
                if len(content) > cls.MAX_BODY_SIZE:
                    logger.warning(f"Content exceeded limit during read: {url}")
                    return None

            return content

        except Exception as e:
            logger.warning(f"Fetch failed: {url} - {e}")
            return None


class WikipediaProvider(ResearchProvider):
    """Wikipedia API provider"""

    BASE_URL = "https://en.wikipedia.org/w/api.php"

    @property
    def name(self) -> str:
        return "wikipedia"

    async def search(self, query: str, max_results: int = 10) -> List[ResearchSource]:
        params = {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srlimit": max_results,
            "format": "json",
        }

        async with httpx.AsyncClient() as client:
            resp = await client.get(self.BASE_URL, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()

        sources = []
        for item in data.get("query", {}).get("search", []):
            title = item["title"]
            page_id = item["pageid"]
            url = f"https://en.wikipedia.org/?curid={page_id}"
            snippet = item["snippet"]

            sources.append(ResearchSource(
                id=f"wikipedia:{page_id}",
                title=title,
                url=url,
                publisher="Wikipedia",
                excerpt=snippet,
                relevance_score=1.0 - (item.get("rank", 0) / 100),
            ))

        return sources

    async def fetch_content(self, url: str) -> Optional[str]:
        # Extract page ID from URL
        import re
        match = re.search(r"curid=(\d+)", url)
        if not match:
            return None

        page_id = match.group(1)
        params = {
            "action": "query",
            "prop": "extracts",
            "pageids": page_id,
            "explaintext": True,
            "format": "json",
        }

        async with httpx.AsyncClient() as client:
            resp = await client.get(self.BASE_URL, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()

        pages = data.get("query", {}).get("pages", {})
        page = pages.get(page_id, {})
        return page.get("extract", "")


class GitHubProvider(ResearchProvider):
    """GitHub API provider for code/technical docs"""

    BASE_URL = "https://api.github.com"

    @property
    def name(self) -> str:
        return "github"

    async def search(self, query: str, max_results: int = 10) -> List[ResearchSource]:
        params = {
            "q": f"{query} in:readme,description",
            "sort": "stars",
            "order": "desc",
            "per_page": max_results,
        }

        headers = {"Accept": "application/vnd.github.v3+json"}
        # Add token if available
        # token = os.getenv("GITHUB_TOKEN")
        # if token:
        #     headers["Authorization"] = f"token {token}"

        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.BASE_URL}/search/repositories",
                params=params,
                headers=headers,
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()

        sources = []
        for item in data.get("items", []):
            sources.append(ResearchSource(
                id=f"github:{item['id']}",
                title=item["full_name"],
                url=item["html_url"],
                publisher="GitHub",
                date=item["updated_at"],
                excerpt=item["description"] or "",
                relevance_score=min(item["stargazers_count"] / 10000, 1.0),
            ))

        return sources

    async def fetch_content(self, url: str) -> Optional[str]:
        # Fetch README
        import re
        match = re.search(r"github\.com/([^/]+)/([^/]+)", url)
        if not match:
            return None

        owner, repo = match.groups()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.BASE_URL}/repos/{owner}/{repo}/readme",
                headers={"Accept": "application/vnd.github.v3.raw"},
                timeout=15,
            )
            if resp.status_code == 200:
                return resp.text
        return None


class ArxivProvider(ResearchProvider):
    """arXiv API provider for academic papers"""

    BASE_URL = "http://export.arxiv.org/api/query"

    @property
    def name(self) -> str:
        return "arxiv"

    async def search(self, query: str, max_results: int = 10) -> List[ResearchSource]:
        params = {
            "search_query": query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "relevance",
        }

        async with httpx.AsyncClient() as client:
            resp = await client.get(self.BASE_URL, params=params, timeout=15)
            resp.raise_for_status()

        # Parse XML (simplified)
        import xml.etree.ElementTree as ET
        root = ET.fromstring(resp.text)

        ns = {"atom": "http://www.w3.org/2005/Atom"}
        sources = []

        for entry in root.findall("atom:entry", ns):
            title = entry.find("atom:title", ns).text.strip()
            summary = entry.find("atom:summary", ns).text.strip()
            link = entry.find("atom:id", ns).text.strip()
            published = entry.find("atom:published", ns).text.strip()

            sources.append(ResearchSource(
                id=f"arxiv:{link.split('/')[-1]}",
                title=title,
                url=link,
                publisher="arXiv",
                date=published,
                excerpt=summary[:500],
                relevance_score=0.8,
            ))

        return sources

    async def fetch_content(self, url: str) -> Optional[str]:
        # arXiv abstracts are usually enough
        return None


class SearXNGProvider(ResearchProvider):
    """SearXNG instance provider (self-hosted metasearch)"""

    def __init__(self, endpoint: str = None):
        self.endpoint = endpoint or getattr(settings, "SEARXNG_ENDPOINT", None)

    @property
    def name(self) -> str:
        return "searxng"

    async def search(self, query: str, max_results: int = 10) -> List[ResearchSource]:
        if not self.endpoint:
            return []

        params = {
            "q": query,
            "format": "json",
            "safesearch": 1,
            "categories": "general",
        }

        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.endpoint}/search",
                params=params,
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()

        sources = []
        for item in data.get("results", [])[:max_results]:
            sources.append(ResearchSource(
                id=f"searxng:{hashlib.md5(item['url'].encode()).hexdigest()[:8]}",
                title=item.get("title", ""),
                url=item.get("url", ""),
                publisher=item.get("engine", "SearXNG"),
                excerpt=item.get("content", "")[:500],
                relevance_score=item.get("score", 0.5),
            ))

        return sources

    async def fetch_content(self, url: str) -> Optional[str]:
        return await SecurityValidator.safe_fetch(httpx.AsyncClient(), url)


class DirectDocProvider(ResearchProvider):
    """Direct documentation fetcher for known official docs"""

    KNOWN_DOMAINS = {
        "docs.python.org": "Python",
        "developer.mozilla.org": "MDN",
        "docs.djangoproject.com": "Django",
        "flask.palletsprojects.com": "Flask",
        "fastapi.tiangolo.com": "FastAPI",
        "react.dev": "React",
        "vuejs.org": "Vue",
        "nodejs.org": "Node.js",
        "golang.org": "Go",
        "rust-lang.org": "Rust",
        "kubernetes.io": "Kubernetes",
        "docs.docker.com": "Docker",
        "github.com": "GitHub",
        "git-scm.com": "Git",
        "postgresql.org": "PostgreSQL",
        "redis.io": "Redis",
        "mongodb.com": "MongoDB",
        "elasticsearch.co": "Elasticsearch",
    }

    @property
    def name(self) -> str:
        return "direct_docs"

    async def search(self, query: str, max_results: int = 10) -> List[ResearchSource]:
        # This provider doesn't search - it's used for direct fetching
        return []

    async def fetch_content(self, url: str) -> Optional[str]:
        return await SecurityValidator.safe_fetch(httpx.AsyncClient(), url)

    @classmethod
    def is_known_domain(cls, url: str) -> bool:
        parsed = urlparse(url)
        return parsed.hostname in cls.KNOWN_DOMAINS

    @classmethod
    def get_publisher(cls, url: str) -> str:
        parsed = urlparse(url)
        return cls.KNOWN_DOMAINS.get(parsed.hostname, parsed.hostname)


class ResearchManager:
    """Manages multiple research providers with caching"""

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self.providers: Dict[str, ResearchProvider] = {
            "wikipedia": WikipediaProvider(),
            "github": GitHubProvider(),
            "arxiv": ArxivProvider(),
            "direct_docs": DirectDocProvider(),
        }

        # Add SearXNG if configured
        searxng_endpoint = getattr(settings, "SEARXNG_ENDPOINT", None)
        if searxng_endpoint:
            self.providers["searxng"] = SearXNGProvider(searxng_endpoint)

    def _cache_key(self, provider: str, query: str) -> str:
        return hashlib.sha256(f"{provider}:{query}".encode()).hexdigest()[:16]

    def _get_cached(self, key: str) -> Optional[List[ResearchSource]]:
        cache_file = self.cache_dir / f"{key}.json"
        if cache_file.exists():
            # Check age (7 days)
            age = time.time() - cache_file.stat().st_mtime
            if age < 7 * 24 * 3600:
                data = json.loads(cache_file.read_text())
                return [ResearchSource(**s) for s in data]
        return None

    def _save_cache(self, key: str, sources: List[ResearchSource]):
        cache_file = self.cache_dir / f"{key}.json"
        cache_file.write_text(json.dumps([asdict(s) for s in sources], indent=2))

    async def research_topic(
        self,
        topic: str,
        sub_queries: List[str] = None,
        enabled_providers: List[str] = None,
        max_results_per_query: int = 5,
    ) -> Dict[str, Any]:
        """Research a topic using multiple queries and providers"""
        if enabled_providers is None:
            enabled_providers = list(self.providers.keys())

        if sub_queries is None:
            sub_queries = [topic]

        all_sources = []
        all_evidence = []

        for query in sub_queries:
            for provider_name in enabled_providers:
                provider = self.providers.get(provider_name)
                if not provider:
                    continue

                cache_key = self._cache_key(provider_name, query)
                cached = self._get_cached(cache_key)

                if cached:
                    sources = cached
                else:
                    try:
                        sources = await provider.search(query, max_results_per_query)
                        self._save_cache(cache_key, sources)
                    except Exception as e:
                        logger.warning(f"Provider {provider_name} failed for '{query}': {e}")
                        continue

                for source in sources:
                    # Fetch content for top results
                    if source.relevance_score > 0.5:
                        content = await provider.fetch_content(source.url)
                        if content:
                            source.excerpt = content[:2000]

                all_sources.extend(sources)

        # Deduplicate by URL
        seen_urls = set()
        unique_sources = []
        for s in all_sources:
            if s.url not in seen_urls:
                seen_urls.add(s.url)
                unique_sources.append(s)

        # Sort by relevance
        unique_sources.sort(key=lambda s: s.relevance_score, reverse=True)

        return {
            "topic": topic,
            "queries": sub_queries,
            "sources": [asdict(s) for s in unique_sources[:20]],
            "evidence": all_evidence,
            "provider_stats": {p: len([s for s in unique_sources if s.id.startswith(p)]) for p in enabled_providers},
        }

    async def get_evidence_for_claims(
        self,
        claims: List[str],
        enabled_providers: List[str] = None,
    ) -> List[EvidenceRecord]:
        """Get evidence for specific claims"""
        evidence = []

        for i, claim in enumerate(claims):
            result = await self.research_topic(
                topic=claim,
                sub_queries=[claim],
                enabled_providers=enabled_providers,
                max_results_per_query=3,
            )

            for source_data in result["sources"]:
                evidence.append(EvidenceRecord(
                    claim_id=f"claim_{i}",
                    source_ids=[source_data["id"]],
                    supports=True,  # Would need NLI to determine
                    excerpt=source_data["excerpt"][:500],
                ))

        return evidence