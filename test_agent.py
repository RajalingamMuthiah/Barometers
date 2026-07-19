import asyncio
import os
from dotenv import load_dotenv

# Force load the .env variables from your root directory
load_dotenv()

# Double check that the key exists before running the graph
if not os.getenv("GROQ_API_KEY"):
    print("WARNING: GROQ_API_KEY not found in .env file!")

from app.services.inventory_agent import inventory_graph

async def run_test():
    print("--- TEST 1: COMPLETE DATA ---")
    state_1 = {"raw_transcript": "Add 12 units of tomatoes to rack 4"}
    result_1 = await inventory_graph.ainvoke(state_1)
    print(result_1)

    print("\n--- TEST 2: MISSING DATA ---")
    state_2 = {"raw_transcript": "Put 85 in the main shelf"}
    result_2 = await inventory_graph.ainvoke(state_2)
    print(result_2)

if __name__ == "__main__":
    asyncio.run(run_test())