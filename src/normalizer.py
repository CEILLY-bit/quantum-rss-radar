"""
Paper metadata normalizer for the Quantum RSS Radar system.
"""

import re
from typing import List, Dict, Any
import logging

from .models import Paper

logger = logging.getLogger(__name__)


def normalize_title(title: str) -> str:
    """
    Normalize paper title.
    
    Args:
        title: Raw title
        
    Returns:
        Normalized title
    """
    # Remove extra whitespace
    title = title.strip()
    
    # Remove arXiv suffix if present
    if "[arXiv:" in title:
        title = title.split("[arXiv:")[0].strip()
    
    # Capitalize first letter of each word (but preserve acronyms)
    words = title.split()
    normalized_words = []
    for word in words:
        if word.isupper() or word.islower():
            # For all-uppercase or all-lowercase words, capitalize first letter
            normalized_words.append(word.capitalize())
        else:
            # Preserve existing capitalization (e.g., "PhD", "LLM")
            normalized_words.append(word)
    
    return " ".join(normalized_words)


def normalize_authors(authors: List[str]) -> List[str]:
    """
    Normalize author names.
    
    Args:
        authors: List of raw author names
        
    Returns:
        List of normalized author names
    """
    normalized = []
    
    for author in authors:
        if not author or author.strip() == "":
            continue
        
        # Remove extra whitespace
        author = author.strip()
        
        # Handle common patterns
        # Remove email addresses
        if "@" in author:
            author = author.split("<")[0].strip()
        
        # Remove affiliations in parentheses
        if "(" in author and ")" in author:
            # Try to remove institutional affiliations
            # e.g., "John Doe (Harvard University)" -> "John Doe"
            author = re.sub(r'\s*\([^)]*\)$', '', author)
        
        # Standardize name format
        # Handle "Doe, John" format
        if "," in author and author.count(",") == 1:
            last, first = author.split(",")
            author = f"{first.strip()} {last.strip()}"
        
        # Capitalize properly
        parts = author.split()
        capitalized_parts = []
        for part in parts:
            if "-" in part:
                # Handle hyphenated names
                subparts = part.split("-")
                capitalized_subparts = [s.capitalize() for s in subparts]
                capitalized_parts.append("-".join(capitalized_subparts))
            elif part.isupper() and len(part) > 1:
                # Preserve all-caps names (like "MIT")
                capitalized_parts.append(part)
            elif part.lower() in ["van", "von", "de", "der", "la"]:
                # Preserve lowercase particles
                capitalized_parts.append(part.lower())
            else:
                capitalized_parts.append(part.capitalize())
        
        author = " ".join(capitalized_parts)
        normalized.append(author)
    
    return normalized


def normalize_abstract(abstract: str) -> str:
    """
    Normalize paper abstract.
    
    Args:
        abstract: Raw abstract
        
    Returns:
        Normalized abstract
    """
    if not abstract:
        return ""
    
    # Remove HTML tags
    import html
    abstract = html.unescape(abstract)
    
    # Remove common LaTeX/math formatting
    abstract = re.sub(r'\$[^$]+\$', '[MATH]', abstract)  # Inline math
    abstract = re.sub(r'\\[a-zA-Z]+\{[^}]+\}', '', abstract)  # LaTeX commands
    
    # Remove URLs
    abstract = re.sub(r'https?://\S+', '[URL]', abstract)
    
    # Remove excessive whitespace
    abstract = re.sub(r'\s+', ' ', abstract)
    
    # Capitalize first letter
    abstract = abstract.strip()
    if abstract and not abstract[0].isupper():
        abstract = abstract[0].upper() + abstract[1:]
    
    # Ensure it ends with a period
    if abstract and not abstract.endswith(('.', '!', '?')):
        abstract = abstract + '.'
    
    return abstract


def normalize_paper(paper: Paper) -> Paper:
    """
    Normalize all metadata in a paper.
    
    Args:
        paper: Input paper
        
    Returns:
        Normalized paper (new instance)
    """
    logger.debug(f"Normalizing paper: {paper.title[:50]}...")
    
    # Create a copy of the paper
    normalized = paper.copy()
    
    # Normalize title
    normalized.title = clean_title(paper.title)
    
    # Normalize authors
    normalized.authors = normalize_authors(paper.authors)
    
    # Normalize abstract
    normalized.abstract = normalize_abstract(paper.abstract)
    
    # Clean up link
    if paper.link:
        # Remove tracking parameters
        if "?" in paper.link:
            base = paper.link.split("?")[0]
            # Keep arXiv IDs
            if "arxiv.org" in base:
                normalized.link = base
    
    # Extract and clean categories
    if "categories" in paper.raw_data:
        categories = paper.raw_data["categories"]
        if isinstance(categories, list):
            # Flatten categories
            flat_categories = []
            for cat in categories:
                if isinstance(cat, dict) and "term" in cat:
                    flat_categories.append(cat["term"])
                elif isinstance(cat, str):
                    flat_categories.append(cat)
            paper.raw_data["categories"] = flat_categories
    
    return normalized


def normalize_papers(papers: List[Paper]) -> List[Paper]:
    """
    Normalize a list of papers.
    
    Args:
        papers: List of input papers
        
    Returns:
        List of normalized papers
    """
    logger.info(f"Normalizing {len(papers)} papers")
    
    normalized_papers = []
    for paper in papers:
        try:
            normalized = normalize_paper(paper)
            normalized_papers.append(normalized)
        except Exception as e:
            logger.warning(f"Failed to normalize paper {paper.id}: {e}")
            # Keep original paper if normalization fails
            normalized_papers.append(paper)
    
    logger.info(f"Normalized {len(normalized_papers)} papers")
    return normalized_papers


def extract_keywords_from_title(title: str) -> List[str]:
    """
    Extract potential keywords from paper title.
    
    Args:
        title: Paper title
        
    Returns:
        List of potential keywords
    """
    # Common stop words to remove
    stop_words = {
        'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
        'of', 'with', 'by', 'from', 'up', 'about', 'into', 'over', 'after',
        'using', 'via', 'based', 'approach', 'method', 'model', 'system',
        'analysis', 'study', 'investigation', 'paper', 'article', 'review'
    }
    
    # Clean title
    title = title.lower()
    title = re.sub(r'[^\w\s-]', ' ', title)  # Remove punctuation
    
    # Split into words
    words = title.split()
    
    # Filter stop words and short words
    keywords = []
    for word in words:
        if (word not in stop_words and 
            len(word) > 3 and 
            not word.isnumeric() and
            word not in keywords):
            keywords.append(word)
    
    return keywords[:10]  # Return top 10 keywords


def enrich_paper_metadata(paper: Paper) -> Paper:
    """
    Enrich paper metadata with additional derived fields.
    
    Args:
        paper: Input paper
        
    Returns:
        Enriched paper
    """
    enriched = paper.model_copy(deep=True)
    if "sciencedirect.com/" in paper.link.lower():
        _supplement(enriched)
    
    # Extract keywords from title
    keywords = extract_keywords_from_title(paper.title)
    
    # Add to raw data
    enriched.raw_data["derived_keywords"] = keywords
    
    # Determine if it's a review paper based on title
    title_lower = paper.title.lower()
    is_review = any(term in title_lower for term in [
        'review', 'survey', 'overview', 'perspective', 'tutorial',
        'introduction to', 'state of the art', 'comprehensive study'
    ])
    enriched.raw_data["is_review"] = is_review
    
    # Estimate reading time from abstract length
    word_count = len(enriched.abstract.split())
    reading_time_minutes = max(1, word_count // 200)  # ~200 words per minute
    enriched.raw_data["estimated_reading_time_minutes"] = reading_time_minutes
    
    return enriched
def _plain(value):
    import html
    return " ".join(re.sub(r"<[^>]+>", "", html.unescape(value or "")).split())


def _key(value):
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKC", _plain(value)).casefold()
                   if ch.isalnum())


def _lookup(url, params=None):
    import json
    from urllib.request import Request, urlopen
    from urllib.parse import urlencode
    if params:
        url += "?" + urlencode(params)
    req = Request(url, headers={"User-Agent": "MaterialsDigest/1.0 (https://github.com/CEILLY-bit/quantum-rss-radar)"})
    with urlopen(req, timeout=6) as response:
        return json.loads(response.read(3000000))


def _supplement(p):
    from urllib.parse import quote
    raw = _plain(re.sub(r"</(?:p|div|li)>", " ", p.abstract or "", flags=re.I))
    names = re.search(r"Author\(s\):\s*(.+?)(?:\s+Abstract\b|$)", raw, re.I)
    if not p.authors and names:
        p.authors = [v.strip().rstrip(".") for v in names[1].split(",") if v.strip()]
    metadata = re.search(r"publication date\s*:|author\(s\)\s*:|^source\s*:", raw, re.I)
    abstract = re.split(r"\bAbstract\s*[:：]?\s*", raw, flags=re.I)[-1]
    if metadata and abstract == raw:
        abstract = ""
    p.abstract = abstract if len(abstract.split()) >= 25 else ""
    origin = "RSS" if p.abstract else ""
    pii = re.search(r"/pii/(S[a-z0-9]+)", p.link, re.I)
    doi = (p.doi or "").lower()
    try:
        base = "https://api.crossref.org/works"
        if doi:
            hits = [_lookup(base + "/" + quote(doi, safe="/"))["message"]]
        else:
            hits = _lookup(base, {"query.title": _plain(p.title), "rows": 5})["message"]["items"]
        matches = {}
        for hit in hits:
            candidate = (hit.get("DOI") or "").lower()
            if not candidate.startswith("10.") or (doi and doi != candidate):
                continue
            ids = [i.lower() for i in hit.get("alternative-id", []) if i]
            journals = [_key(v) for v in hit.get("container-title", [])]
            exact_pii = pii and pii[1].lower() in ids
            if pii and any(i.startswith("s") and len(i)==17 for i in ids) and not exact_pii:
                continue
            if not (doi or exact_pii or (_key(p.feed_name) in journals and
                    _key(p.title) in [_key(v) for v in hit.get("title", [])])):
                continue
            matches[candidate] = hit
        if len(matches) == 1:
            doi, hit = next(iter(matches.items()))
            p.doi = doi
            names = [" ".join(filter(None, [a.get("given"), a.get("family") or a.get("name")]))
                     for a in hit.get("author", [])]
            p.authors = list(filter(None, names)) or p.authors
            body = _plain(hit.get("abstract"))
            if not usable(p.abstract) and usable(body):
                p.abstract, origin = body, "Crossref"
    except Exception as exc:
        logger.warning("Crossref lookup skipped: %s", type(exc).__name__)
    if doi and not usable(p.abstract):
        try:
            record = _lookup("https://api.openalex.org/works/https://doi.org/" + quote(doi, safe="/"))
            index = record.get("abstract_inverted_index") or {}
            words = sorted((pos, word) for word, positions in index.items() for pos in positions)
            if (str(record.get("doi")).lower() == "https://doi.org/" + doi and len(words) >= 25
                    and [x for x, _ in words] == list(range(len(words)))):
                p.abstract = " ".join(word for _, word in words)
                origin = "OpenAlex"
        except Exception as exc:
            logger.warning("OpenAlex lookup skipped: %s", type(exc).__name__)
    if doi and not usable(p.abstract):
        try:
            item = _lookup("https://api.semanticscholar.org/graph/v1/paper/DOI:" +
                           quote(doi, safe="/"), {"fields": "externalIds,abstract,authors"})
            if str((item.get("externalIds") or {}).get("DOI")).lower() == doi:
                if not p.authors:
                    p.authors = [a["name"] for a in item.get("authors", []) if a.get("name")]
                body = _plain(item.get("abstract"))
                if usable(body):
                    p.abstract, origin = body, "Semantic Scholar"
        except Exception as exc:
            logger.warning("Semantic Scholar lookup skipped: %s", type(exc).__name__)
    if not usable(p.abstract):
        p.abstract, origin = "", ""
    p.raw_data["abstract_source"] = origin or "仅标题"
    logger.info("Abstract source: %s | %s", p.raw_data["abstract_source"], p.feed_name)



def usable(body):
    text = _plain(body)
    return (len(text.split()) >= 50 and not re.search(
        r"publication date\s*:|author\(s\)\s*:|^source\s*:|abstract (unavailable|not available)",
        text, re.I))


def clean_title(value):
    import html
    text = html.unescape(value)
    text = re.sub(r"<sub>\s*([0-9]+)\s*</sub>",
                  lambda m: m[1].translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")),
                  text, flags=re.I)
    return _plain(text)

