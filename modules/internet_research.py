import requests
import json
import re
from typing import List, Dict, Optional, Tuple
from urllib.parse import urlparse, quote_plus
import time
from bs4 import BeautifulSoup
import ollama
from concurrent.futures import ThreadPoolExecutor, as_completed

class InternetResearch:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.ai_model = "gemma3:latest"
        
    def generate_search_queries(self, user_query: str) -> List[str]:
        """Use AI to generate multiple search queries for comprehensive research."""
        prompt = f"""
        Given the user query: "{user_query}"
        
        Generate 3-5 different search queries that would help gather comprehensive information. 
        Make them specific, varied, and complementary to each other.
        
        Return only the queries, one per line, without numbering or formatting.
        """
        
        try:
            response = ollama.chat(
                model=self.ai_model,
                messages=[{"role": "user", "content": prompt}]
            )
            queries = response["message"]["content"].strip().split('\n')
            # Clean up queries
            queries = [q.strip() for q in queries if q.strip()]
            return queries[:5]  # Limit to 5 queries
        except Exception as e:
            print(f"Error generating search queries: {e}")
            # Fallback to simple query
            return [user_query]
    
    def search_google(self, query: str, num_results: int = 10) -> List[Dict]:
        """Search broadly (multiple engines) and return diverse results (URLs + snippets)."""
        results: List[Dict] = []

        def add_result(title: str, url: str, snippet: str):
            if not url:
                return
            try:
                parsed = urlparse(url)
                if not parsed.scheme:
                    # Fix protocol-relative or relative URLs
                    if url.startswith('//'):
                        url = 'https:' + url
                # Basic de-duplication by URL
                if not any(r['url'] == url for r in results):
                    results.append({'title': title.strip() if title else url, 'url': url, 'snippet': (snippet or '').strip(), 'query': query})
            except Exception:
                pass

        # Engine 1: Bing HTML (generally reliable for basic scraping)
        try:
            bing_url = f"https://www.bing.com/search?q={quote_plus(query)}&count={min(10, num_results)}"
            resp = self.session.get(bing_url, timeout=10)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, 'html.parser')
                for li in soup.select('li.b_algo'):
                    a = li.select_one('h2 a')
                    snippet_el = li.select_one('.b_caption p')
                    if a and a.get('href'):
                        add_result(a.get_text(), a['href'], snippet_el.get_text() if snippet_el else '')
                    if len(results) >= num_results:
                        break
        except Exception as e:
            print(f"Bing search failed: {e}")

        # Engine 2: DuckDuckGo HTML (fallback)
        if len(results) < num_results:
            try:
                ddg_url = f"https://duckduckgo.com/html/?q={quote_plus(query)}"
                resp = self.session.get(ddg_url, timeout=10)
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, 'html.parser')
                    for div in soup.select('div.result'):
                        a = div.select_one('a.result__a')
                        snip = div.select_one('a.result__snippet')
                        if a and a.get('href'):
                            href = a['href']
                            if href.startswith('/l/?uddg='):
                                href = href.split('/l/?uddg=')[1]
                            add_result(a.get_text(), href, snip.get_text() if snip else '')
                        if len(results) >= num_results:
                            break
            except Exception as e:
                print(f"DuckDuckGo search failed: {e}")

        # Engine 3: Wikipedia opensearch (targeted factual fallback)
        if len(results) < num_results:
            try:
                wiki_url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={quote_plus(query)}&limit={num_results - len(results)}&format=json"
                wiki_resp = self.session.get(wiki_url, timeout=10)
                if wiki_resp.status_code == 200:
                    data = wiki_resp.json()
                    titles, urls = (data[1] if len(data) > 1 else []), (data[3] if len(data) > 3 else [])
                    for title, link in zip(titles, urls):
                        add_result(title, link, f"Wikipedia article about {title}")
                        if len(results) >= num_results:
                            break
            except Exception as e:
                print(f"Wikipedia search failed: {e}")

        # Limit by domain to increase diversity
        domain_seen: Dict[str, int] = {}
        diverse: List[Dict] = []
        for r in results:
            try:
                domain = urlparse(r['url']).netloc
            except Exception:
                continue
            if domain_seen.get(domain, 0) >= 2:
                continue
            domain_seen[domain] = domain_seen.get(domain, 0) + 1
            diverse.append(r)
            if len(diverse) >= num_results:
                break

        return diverse
    
    def extract_content_from_url(self, url: str) -> Optional[str]:
        """Extract main content from a webpage."""
        try:
            response = self.session.get(url, timeout=10)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Remove script and style elements
                for script in soup(["script", "style", "nav", "header", "footer"]):
                    script.decompose()
                
                # Special handling for Wikipedia
                if 'wikipedia.org' in url:
                    # Extract Wikipedia content
                    content_div = soup.find('div', {'id': 'mw-content-text'})
                    if content_div:
                        # Remove navigation and other non-content elements
                        for elem in content_div.find_all(['table', 'div'], class_=['navbox', 'reflist', 'toc']):
                            elem.decompose()
                        
                        # Get paragraphs
                        paragraphs = content_div.find_all('p')
                        text_parts = []
                        for p in paragraphs[:10]:  # First 10 paragraphs
                            text = p.get_text().strip()
                            if text and len(text) > 50:  # Only meaningful paragraphs
                                text_parts.append(text)
                        
                        if text_parts:
                            return ' '.join(text_parts)[:5000]
                
                # Try to find main content
                main_content = None
                
                # Look for common content containers
                for selector in ['main', 'article', '.content', '.post-content', '.entry-content', '#content']:
                    main_content = soup.select_one(selector)
                    if main_content:
                        break
                
                if not main_content:
                    # Fallback to body content
                    main_content = soup.find('body')
                
                if main_content:
                    # Extract text and clean it
                    text = main_content.get_text()
                    # Clean up whitespace
                    text = re.sub(r'\s+', ' ', text).strip()
                    # Limit content length
                    return text[:5000] if len(text) > 5000 else text
                
            return None
            
        except Exception as e:
            print(f"Error extracting content from {url}: {e}")
            return None
    
    def gather_information(self, user_query: str, max_sources: int = 10) -> Dict:
        """Gather comprehensive information from multiple sources."""
        print(f"🔍 Researching: {user_query}")
        
        # Generate search queries
        search_queries = self.generate_search_queries(user_query)
        print(f"Generated {len(search_queries)} search queries")
        
        all_results: List[Dict] = []
        # Collect results from multiple queries
        for query in search_queries:
            print(f"Searching for: {query}")
            all_results.extend(self.search_google(query, num_results=10))

        # De-duplicate by URL across queries
        seen_urls = set()
        deduped_results: List[Dict] = []
        for r in all_results:
            url = r.get('url')
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            deduped_results.append(r)

        # Limit total unique pages to scrape
        deduped_results = deduped_results[:max_sources]

        # Fetch content in parallel for speed
        all_content: List[Dict] = []
        def fetch(result: Dict) -> Optional[Tuple[Dict, str]]:
            url = result.get('url')
            content = self.extract_content_from_url(url) if url else None
            return (result, content) if content else None

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(fetch, r) for r in deduped_results]
            for fut in as_completed(futures):
                try:
                    out = fut.result(timeout=20)
                    if out:
                        result, content = out
                        all_content.append({
                            'url': result['url'],
                            'title': result['title'],
                            'content': content,
                            'query': result['query']
                        })
                except Exception:
                    pass
        
        # Limit total sources
        all_content = all_content[:max_sources]
        
        return {
            'user_query': user_query,
            'search_queries': search_queries,
            'sources': all_content,
            'total_sources': len(all_content)
        }
    
    def analyze_and_synthesize(self, research_data: Dict) -> str:
        """Use AI to analyze gathered information and provide a comprehensive answer."""
        user_query = research_data['user_query']
        sources = research_data['sources']
        
        if not sources:
            return f"I couldn't find any relevant information about '{user_query}'. Please try rephrasing your question or check your internet connection."
        
        # Prepare context for AI (no links in output; cross-check facts)
        context_parts = []
        for i, source in enumerate(sources, 1):
            # Only include title label, not URL, to avoid linky outputs
            context_parts.append(f"Source {i} ({source['title']}):\n{source['content'][:1200]}")

        context = "\n\n".join(context_parts)

        prompt = f"""
        You are a careful research assistant. You have extracted content from multiple web pages for the question below.

        Question: {user_query}

        Research Notes (multiple sources):
        {context}

        Task:
        - Cross-check and synthesize the information as a human researcher would after opening ~5–10 pages.
        - Prefer facts that appear consistently across 2+ sources. Flag disagreements briefly.
        - Provide a clear, concise, human-style answer that states the final conclusion first.
        - Do NOT include URLs or link references in your answer.
        - You may mention generic source types (e.g., “encyclopedia entry”, “news report”), but no links.
        - Keep it focused and factual; avoid speculation.

        Final answer (no links):
        """
        
        try:
            response = ollama.chat(
                model=self.ai_model,
                messages=[{"role": "user", "content": prompt}]
            )
            return response["message"]["content"]
            
        except Exception as e:
            print(f"Error analyzing research data: {e}")
            return f"Error processing research data: {e}"
    
    def research_and_answer(self, user_query: str) -> str:
        """Complete research workflow: gather info and provide answer."""
        print(f"🚀 Starting comprehensive research for: {user_query}")
        
        # Gather information
        research_data = self.gather_information(user_query)
        
        if not research_data['sources']:
            return f"I couldn't find any relevant information about '{user_query}'. Please try rephrasing your question."
        
        print(f"📚 Found {len(research_data['sources'])} sources, analyzing...")
        
        # Analyze and synthesize
        answer = self.analyze_and_synthesize(research_data)
        
        # Return answer only (no links appended)
        return answer

# Convenience functions for the module system
def research_topic(query: str) -> str:
    """Research a topic and return a comprehensive answer."""
    researcher = InternetResearch()
    return researcher.research_and_answer(query)

def search_web(query: str) -> str:
    """Search the web for information about a query."""
    researcher = InternetResearch()
    return researcher.research_and_answer(query)

def get_latest_news(topic: str = "technology") -> str:
    """Get latest news about a specific topic."""
    researcher = InternetResearch()
    query = f"latest news about {topic} today"
    return researcher.research_and_answer(query)

def fact_check(claim: str) -> str:
    """Fact check a specific claim or statement."""
    researcher = InternetResearch()
    query = f"fact check: {claim}"
    return researcher.research_and_answer(query)

# Test the module
if __name__ == "__main__":
    researcher = InternetResearch()
    
    # Test queries
    test_queries = [
        "What are the latest developments in AI technology?",
        "How does quantum computing work?",
        "What are the health benefits of meditation?"
    ]
    
    for query in test_queries:
        print(f"\n{'='*60}")
        print(f"Testing: {query}")
        print(f"{'='*60}")
        answer = researcher.research_and_answer(query)
        print(answer[:500] + "..." if len(answer) > 500 else answer)
        print("\n")
