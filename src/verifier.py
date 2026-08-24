from typing import Tuple, Dict, Any
import requests
from bs4 import BeautifulSoup
from src.config import WEBSITE_CACHE_FILE
from src.classifier import detect_services_in_text, ServiceDetectionResult
from src.utils import load_json_file, save_json_file, logger

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


class WebpageVerifier:
    def __init__(self):
        self.cache: Dict[str, Any] = load_json_file(WEBSITE_CACHE_FILE)
        self.dirty_count = 0

    def save_cache(self) -> None:
        if self.dirty_count > 0:
            save_json_file(WEBSITE_CACHE_FILE, self.cache)
            self.dirty_count = 0

    def verify_url(self, url: str) -> Tuple[bool, str, ServiceDetectionResult]:
        """Fetches and caches webpage HTML text, verifying treatment mentions."""
        if not url or not url.startswith("http"):
            return False, "NO_URL", ServiceDetectionResult()

        cache_key = url.strip().lower()
        if cache_key in self.cache:
            entry = self.cache[cache_key]
            text = entry.get("text", "")
            status = entry.get("status", "CACHED")
            detection = detect_services_in_text(text)
            return detection.has_any_treatment, status, detection

        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-GB,en;q=0.9",
        }

        try:
            resp = requests.get(url, headers=headers, timeout=10, allow_redirects=True)
            if resp.status_code != 200:
                self.cache[cache_key] = {"status": f"HTTP_{resp.status_code}", "text": ""}
                self.dirty_count += 1
                return False, f"HTTP_{resp.status_code}", ServiceDetectionResult()

            soup = BeautifulSoup(resp.text, "html.parser")
            for elem in soup(["script", "style", "nav", "footer", "noscript", "svg"]):
                elem.decompose()

            page_text = soup.get_text(separator=" ", strip=True)
            detection = detect_services_in_text(page_text)

            self.cache[cache_key] = {
                "status": "SCRAPED",
                "text": page_text[:5000],  # Store first 5k characters in cache
            }
            self.dirty_count += 1

            if self.dirty_count >= 10:
                self.save_cache()

            if detection.has_any_treatment:
                return True, "WEBSITE_CONFIRMED", detection
            else:
                return False, "PAGE_NO_KEYWORDS", detection

        except requests.exceptions.Timeout:
            self.cache[cache_key] = {"status": "TIMEOUT", "text": ""}
            self.dirty_count += 1
            return False, "TIMEOUT", ServiceDetectionResult()
        except requests.exceptions.RequestException as e:
            logger.debug(f"Webpage scrape failed for {url}: {e}")
            self.cache[cache_key] = {"status": "SCRAPE_FAILED", "text": ""}
            self.dirty_count += 1
            return False, "SCRAPE_FAILED", ServiceDetectionResult()
        except Exception as e:
            logger.debug(f"Parsing error for {url}: {e}")
            return False, "PARSE_ERROR", ServiceDetectionResult()
