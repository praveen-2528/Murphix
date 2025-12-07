# Internet Research Capabilities

Murphix now includes comprehensive internet research capabilities that allow the AI to gather information from the web and provide detailed, well-structured answers.

## Features

### 🔍 **Intelligent Search Query Generation**
- The AI automatically generates multiple search queries for comprehensive research
- Queries are varied and complementary to ensure thorough coverage
- Handles complex topics by breaking them into specific search terms

### 📚 **Multi-Source Information Gathering**
- Searches multiple sources simultaneously
- Extracts content from web pages intelligently
- Respects website rate limits and server resources
- Gathers information from up to 8 different sources per query

### 🤖 **AI-Powered Analysis & Synthesis**
- Uses local AI (Gemma3) to analyze gathered information
- Synthesizes data from multiple sources into coherent answers
- Provides source citations for transparency
- Handles conflicting information appropriately

### 📰 **Specialized Research Functions**

#### `research_topic(query)`
Comprehensive research on any topic with detailed analysis.

**Example:** "Research AI trends in 2024"

#### `get_latest_news(topic)`
Get current news about specific topics.

**Example:** "Get latest news about space exploration"

#### `fact_check(claim)`
Verify claims or statements against multiple sources.

**Example:** "Fact check the claim that AI will replace all jobs by 2030"

#### `search_web(query)`
General web search with comprehensive answer generation.

**Example:** "Search for information about quantum computing"

## Usage Examples

### In the Murphix Interface

1. **Research Current Topics:**
   ```
   "Research the latest developments in renewable energy"
   ```

2. **Get Latest News:**
   ```
   "What's the latest news about artificial intelligence?"
   ```

3. **Fact Checking:**
   ```
   "Fact check the claim that electric cars are worse for the environment"
   ```

4. **Academic Research:**
   ```
   "Research the history of machine learning algorithms"
   ```

### Advanced Usage

The system can combine internet research with other functions:

```
"Research current AI trends and save the findings to a file"
```

This will:
1. Research AI trends from multiple sources
2. Generate a comprehensive report
3. Save the findings to a text file

## Technical Details

### Dependencies
- `requests`: HTTP requests for web scraping
- `beautifulsoup4`: HTML parsing and content extraction
- `ollama`: Local AI model for analysis
- `lxml`: Fast XML/HTML parser

### Installation
```bash
pip install -r requirements.txt
```

### How It Works

1. **Query Analysis**: The AI analyzes the user's question and determines if internet research is needed
2. **Search Generation**: Multiple search queries are generated for comprehensive coverage
3. **Content Gathering**: The system searches Google and extracts content from relevant pages
4. **Content Analysis**: All gathered information is analyzed by the local AI model
5. **Answer Synthesis**: A comprehensive, well-structured answer is generated with source citations

### Privacy & Performance

- **Local Processing**: All AI analysis is done locally using your installed Ollama model
- **No Data Storage**: Web content is processed in memory and not stored permanently
- **Rate Limiting**: Built-in delays to respect website servers
- **Error Handling**: Graceful fallbacks when sources are unavailable

## Testing

Run the test script to verify functionality:

```bash
python test_internet_research.py
```

## Configuration

The system uses the following default settings:
- **AI Model**: `gemma3:latest` (configurable in the module)
- **Max Sources**: 8 sources per research query
- **Content Limit**: 5000 characters per source
- **Search Results**: 3 results per search query

## Limitations

- Requires internet connection
- Depends on website availability and structure
- Some websites may block automated access
- Processing time depends on the number of sources and content length

## Future Enhancements

- Support for additional search engines
- Caching of research results
- Advanced content filtering
- Integration with academic databases
- Real-time news feeds
