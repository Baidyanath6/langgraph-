import os
import requests
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from utils.logging_config import get_logger

logger = get_logger(__name__)

load_dotenv()

# Get the Alpha Vantage API key from environment variables
ALPHA_ADVANTAGE_API_KEY = os.getenv("ALPHA_ADVANTAGE_API_KEY")
if ALPHA_ADVANTAGE_API_KEY is None or ALPHA_ADVANTAGE_API_KEY.strip() == "":
    logger.error("ALPHA_VANTAGE_API_KEY environment variable is not set or is empty. Please set it in your .env file.")
    raise ValueError("ALPHA_VANTAGE_API_KEY environment variable is not set or is empty. Please set it in your .env file.")


search_tool = TavilySearch(max_results=3)

@tool
def calculator(first_num: float, second_num: float, operation: str) -> dict:
    """
    Perform a basic arithmetic operation on two numbers.
    Supported operations: add, sub, mul, div
    """
    try:
        if operation == "add":
            result = first_num + second_num
        elif operation == "sub":
            result = first_num - second_num
        elif operation == "mul":
            result = first_num * second_num
        elif operation == "div":
            if second_num == 0:
                return {"error": "Division by zero is not allowed"}
            result = first_num / second_num
        else:
            return {"error": f"Unsupported operation '{operation}'"}
        
        return {"first_num": first_num, "second_num": second_num, "operation": operation, "result": result}
    except Exception as e:
        logger.error(f"Error in calculator tool: {e}")
        return {"error": str(e)}

@tool
def get_stock_price(symbol: str) -> dict:
    """
    Fetch latest stock price for a given symbol (e.g. 'AAPL', 'TSLA') 
    using Alpha Vantage with API key in the URL.
    """
    try:
        url = f"https://www.alphavantage.co/query?function=GLOBAL_QUOTE&symbol={symbol}&apikey={ALPHA_ADVANTAGE_API_KEY}"
        r = requests.get(url)
        return r.json()
    except Exception as e:
        logger.error(f"Error in get_stock_price tool: {e}")
        return {"error": str(e)}