# LangGraph Agent

A conversational AI agent built with LangGraph, featuring tool integration and a Streamlit web interface.

## Features

- **Multi-tool Agent**: Calculator, web search (Tavily Search), and stock price lookup
- **Persistent Chat History**: SQLite-based conversation storage with thread management
- **Streamlit UI**: Interactive web interface with real-time streaming responses
- **Tool Status Indicators**: Visual feedback when tools are being used

## Tools

- **Calculator**: Basic arithmetic operations (add, sub, mul, div)
- **Web Search**: DuckDuckGo search integration
- **Stock Prices**: Real-time stock data via Alpha Vantage API

## Setup

1. **Install dependencies**:
   ```bash
   uv sync
   ```

2. **Environment variables**:
   Create a `.env` file with:
   ```
   OPENAI_API_KEY=your_openai_api_key
   ALPHA_VANTAGE_API_KEY=your_alpha_vantage_api_key
   ```

3. **Run the application**:
   ```bash
   streamlit run streamlit_tool.py
   ```

## Usage

- Start a new conversation or select from existing chat threads
- Ask questions that may require calculations, web search, or stock data
- The agent will automatically use appropriate tools and display their status
- Chat history is automatically saved and can be managed through the sidebar

## Project Structure

```
├── streamlit_tool.py          # Streamlit web interface
├── langgraph_tool_backend.py  # LangGraph agent configuration
├── src/langchain_tools.py     # Tool definitions
├── utils/logging_config.py    # Logging configuration
└── chatbot.db                 # SQLite database for chat persistence
```