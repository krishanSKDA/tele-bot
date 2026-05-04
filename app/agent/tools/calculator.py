from langchain_core.tools import tool

@tool
def calculator(expression: str) -> str:
    """Evaluate a mathematical expression. Example: 2 + 2 * 10"""
    try:
        result = eval(expression, {"__builtins__": {}})
        return f"🧮 Result: {expression} = {result}"
    except Exception as e:
        return f"Calculation error: {str(e)}"