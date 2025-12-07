#!/usr/bin/env python3
"""
Test script for the internet research functionality
"""

import sys
import os

# Add the current directory to the path so we can import modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_internet_research():
    """Test the internet research functionality"""
    print("🧪 Testing Internet Research Module")
    print("=" * 50)
    
    try:
        from modules.internet_research import InternetResearch
        
        # Create researcher instance
        researcher = InternetResearch()
        
        # Test 1: Generate search queries
        print("\n1. Testing search query generation...")
        queries = researcher.generate_search_queries("latest AI developments")
        print(f"Generated queries: {queries}")
        
        # Test 2: Simple research
        print("\n2. Testing simple research...")
        result = researcher.research_and_answer("What is quantum computing?")
        print(f"Research result (first 200 chars): {result[:200]}...")
        
        # Test 3: Test convenience functions
        print("\n3. Testing convenience functions...")
        from modules.internet_research import research_topic, get_latest_news, fact_check
        
        # Test research_topic
        topic_result = research_topic("machine learning basics")
        print(f"Topic research (first 200 chars): {topic_result[:200]}...")
        
        # Test get_latest_news
        news_result = get_latest_news("technology")
        print(f"Latest news (first 200 chars): {news_result[:200]}...")
        
        # Test fact_check
        fact_result = fact_check("AI will replace all jobs by 2030")
        print(f"Fact check (first 200 chars): {fact_result[:200]}...")
        
        print("\n✅ All tests completed successfully!")
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Make sure all dependencies are installed:")
        print("pip install requests beautifulsoup4 ollama lxml")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_internet_research()
