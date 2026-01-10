from langchain.agents import create_agent
from langchain.tools import tool
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
import getpass, os

# Load environment variables from .env file
load_dotenv()

# Only prompt for API key if it's not in environment variables
openrouter_api_key = os.environ.get("OPENROUTER_API_KEY")
if not openrouter_api_key:
    openrouter_api_key = getpass.getpass("Enter your OpenRouter API Key: ")
    os.environ["OPENROUTER_API_KEY"] = openrouter_api_key


@tool # need @tool so agent knows when to use them
def get_weather(city: str) -> str:
    # This is a docstring
    """Get the weather for a given city.
    
    Args:
        city: The name of the city to get weather for
    """
    return f"It's always sunny in {city}"

# Initialize ChatOpenAI with OpenRouter endpoint
model = ChatOpenAI(
    api_key=openrouter_api_key,
    base_url="https://openrouter.ai/api/v1",
    model="openai/gpt-4o-mini",  # OpenRouter model format: provider/model-name
    temperature=0.7,
)

agent = create_agent(
    model=model,
    tools=[get_weather],
    system_prompt=(
        "You are a helpful assistant. "
        "If a user asks about the weather, call the get_weather tool with the city name"
    )
)

result = agent.invoke(
    {
        "messages": [{
            "role": "user", "content": "what is the weather in sf"
        }]
    }
)

# Print the agent's response
print(result["messages"][-1].content)