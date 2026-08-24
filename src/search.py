import datetime
import time
import requests
from typing import Any, Dict, List, Optional

try:
    from ddgs import DDGS
except ImportError:
    from duckduckgo_search import DDGS

from src.config import (
    SERPER_API_KEY,
    SEARCH_CACHE_FILE,
    SEARCH_DELAY_SECONDS,
)
from src.utils import load_json_file, save_json_file, logger


class CreditExhaustedException(Exception):
    """Raised when Serper.dev credits are exhausted or quota is exceeded."""
    pass


class MaxQueriesReachedException(Exception):
    """Raised when user-defined max queries limit is reached."""
    pass


class SearchEngine:
    def __init__(
        self,
        provider: str = "serper",
        api_key: Optional[str] = None,
        max_queries: Optional[int] = None
    ):
        self.provider = provider.lower()
        self.api_key = api_key or SERPER_API_KEY
        self.max_queries = max_queries
        self.cache: Dict[str, Any] = load_json_file(SEARCH_CACHE_FILE)
        self.dirty_cache_count = 0
        self.credits_exhausted = False
        self.new_queries_count = 0
        self.cached_queries_count = 0

        if self.provider == "serper" and not self.api_key:
            raise ValueError(
                "SERPER_API_KEY is not set. Please add it to your .env file or explicitly "
                "run with '--provider ddgs' to use free DuckDuckGo search."
            )

        logger.info(
            f"Initialized SearchEngine (Provider: {self.provider.upper()}, "
            f"Cached Queries: {len(self.cache)}, Max Query Limit: {self.max_queries or 'Unlimited'})"
        )

    def save_cache(self) -> None:
        """Persists search cache to disk atomically."""
        if self.dirty_cache_count > 0:
            save_json_file(SEARCH_CACHE_FILE, self.cache)
            logger.info(f"Saved search cache ({len(self.cache)} entries to {SEARCH_CACHE_FILE.name})")
            self.dirty_cache_count = 0

    def query(self, search_term: str, num_results: int = 5) -> List[Dict[str, Any]]:
        """Queries search engine with persistent caching, credit guard, and budget limits."""
        cache_key = f"{self.provider}:{search_term.strip().lower()}"

        # 1. Check local cache (Cost: 0 Credits)
        if cache_key in self.cache:
            self.cached_queries_count += 1
            entry = self.cache[cache_key]
            if isinstance(entry, dict) and "results" in entry:
                return entry["results"]
            elif isinstance(entry, list):
                return entry

        # 2. Check Credit Guard
        if self.credits_exhausted:
            raise CreditExhaustedException("Search halted: Serper API quota exhausted or credit limit reached.")

        # 3. Check Max Query Budget
        if self.max_queries and self.new_queries_count >= self.max_queries:
            raise MaxQueriesReachedException(
                f"Search halted: Reached user-configured max query limit ({self.max_queries})."
            )

        # 4. Perform live search (NO silent fallback between providers)
        timestamp_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
        if self.provider == "serper":
            results = self._query_serper(search_term, num_results)
        elif self.provider == "ddgs":
            results = self._query_ddgs(search_term, num_results)
        else:
            raise ValueError(f"Unknown search provider: {self.provider}")

        self.new_queries_count += 1

        # 5. Store structured audit model into cache
        cache_record = {
            "query": search_term,
            "provider": self.provider,
            "timestamp": timestamp_str,
            "status": "success",
            "results": results,
        }
        self.cache[cache_key] = cache_record
        self.dirty_cache_count += 1

        # Periodic cache write
        if self.dirty_cache_count >= 10:
            self.save_cache()

        if SEARCH_DELAY_SECONDS > 0:
            time.sleep(SEARCH_DELAY_SECONDS)

        return results

    def _query_serper(self, query: str, num_results: int = 5) -> List[Dict[str, Any]]:
        """Queries Google via Serper.dev API. Strictly halts on quota exhaustion."""
        url = "https://google.serper.dev/search"
        payload = {
            "q": query,
            "gl": "gb",
            "hl": "en",
            "num": num_results,
        }
        headers = {
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json",
        }

        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=15)

            # Detect quota / credit exhaustion status codes
            if resp.status_code in (400, 401, 403, 429):
                self.credits_exhausted = True
                self.save_cache()
                error_msg = f"Serper.dev quota exhausted or unauthorized (HTTP {resp.status_code}): {resp.text}"
                logger.error(error_msg)
                raise CreditExhaustedException(error_msg)

            resp.raise_for_status()
            data = resp.json()

            # Check payload message for credit exhaustion
            if "message" in data:
                msg_lower = data["message"].lower()
                if "credit" in msg_lower or "limit" in msg_lower or "quota" in msg_lower:
                    self.credits_exhausted = True
                    self.save_cache()
                    raise CreditExhaustedException(f"Serper.dev credit limit reached: {data['message']}")

            items = []
            for org in data.get("organic", []):
                items.append({
                    "title": org.get("title", ""),
                    "url": org.get("link", ""),
                    "snippet": org.get("snippet", ""),
                    "position": org.get("position", len(items) + 1),
                })
            return items

        except requests.exceptions.RequestException as e:
            if hasattr(e, "response") and e.response is not None and e.response.status_code in (403, 429):
                self.credits_exhausted = True
                self.save_cache()
                raise CreditExhaustedException(f"Serper API quota limit reached (HTTP {e.response.status_code})")
            logger.warning(f"Serper request error for '{query}': {e}")
            return []

    def _query_ddgs(self, query: str, num_results: int = 5) -> List[Dict[str, Any]]:
        """Queries DuckDuckGo search."""
        items = []
        try:
            with DDGS() as ddgs:
                try:
                    raw_results = list(ddgs.text(query, region="uk-en", max_results=num_results))
                except TypeError:
                    raw_results = list(ddgs.text(keywords=query, region="uk-en", max_results=num_results))

                for r in raw_results:
                    items.append({
                        "title": r.get("title", ""),
                        "url": r.get("href", "") or r.get("link", ""),
                        "snippet": r.get("body", "") or r.get("snippet", ""),
                        "position": len(items) + 1,
                    })
        except Exception as e:
            logger.warning(f"DuckDuckGo search error for '{query}': {e}")
            time.sleep(1.0)
        return items

    def build_query(
        self,
        trading_name: str,
        postcode: str,
        town: str = "",
        category: str = "aesthetics",
        stage: int = 1
    ) -> str:
        """Constructs targeted, category-aware UK search queries."""
        clean_name = trading_name.replace('"', '').strip()
        clean_postcode = postcode.strip()
        clean_town = town.replace('"', '').strip()

        if category == "aesthetics" or category == "all":
            if stage == 1:
                return f'"{clean_name}" "{clean_postcode}" (aesthetic OR botox OR "private prescription" OR derma OR "weight loss")'
            elif stage == 2 and clean_town:
                return f'"{clean_name}" "{clean_town}" ("aesthetic clinic" OR "private clinic" OR dermatology)'
            else:
                return f'"{clean_name}" "{clean_postcode}" (aesthetic OR botox OR "private prescription" OR derma)'
        elif category == "private_prescriptions":
            return f'"{clean_name}" "{clean_postcode}" ("private prescription" OR "private clinic" OR "independent prescriber")'
        elif category == "hair_loss":
            return f'"{clean_name}" "{clean_postcode}" ("hair loss" OR alopecia OR minoxidil OR finasteride)'
        elif category == "weight_management":
            return f'"{clean_name}" "{clean_postcode}" ("weight loss" OR "medical weight loss" OR Mounjaro OR Wegovy)'
        elif category == "skin_conditions" or category == "dermatology":
            return f'"{clean_name}" "{clean_postcode}" (dermatology OR acne OR eczema OR rosacea OR "skin clinic")'
        else:
            return f'"{clean_name}" "{clean_postcode}" (aesthetic OR botox OR "private prescription")'
