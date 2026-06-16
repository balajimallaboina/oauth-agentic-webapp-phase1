"""
CrewAI crew definitions for Phase 1 (compatible with crewai>=1.0.0).

Two crews:
  1. Research crew  — Researcher + Writer pair that produces a short report
  2. Summary crew   — single Analyst agent that summarises provided text

Both are async-friendly: synchronous .kickoff() runs in a thread pool
so it doesn't block FastAPI's event loop.
"""
import asyncio
from functools import partial

from crewai import Agent, Crew, Process, Task
from crewai.tools import tool


# ── Tools ─────────────────────────────────────────────────────────────────────
# In 1.x, the simplest way to define a tool is the @tool decorator.
# Replace echo_tool with real tools (e.g. SerperDevTool, FileReadTool) later.

@tool("Echo tool")
def echo_tool(text: str) -> str:
    """Returns the input string unchanged. Useful for testing agent wiring."""
    return f"[Echo] {text}"


# ── Research crew ─────────────────────────────────────────────────────────────

def _build_research_crew(topic: str, user_name: str) -> Crew:
    researcher = Agent(
        role="Research Analyst",
        goal=f"Gather key facts and recent developments about: {topic}",
        backstory=(
            "You are a thorough research analyst who synthesises information "
            "clearly and concisely. You always cite what you know and flag uncertainty."
        ),
        tools=[echo_tool],
        verbose=True,
    )

    writer = Agent(
        role="Technical Writer",
        goal="Turn research findings into a clear, structured summary",
        backstory=(
            "You excel at taking raw research notes and crafting them into "
            "executive-friendly summaries with clear sections."
        ),
        verbose=True,
    )

    research_task = Task(
        description=(
            f"Research the topic: '{topic}'. "
            f"This request came from {user_name}. "
            "Provide 3-5 key points with brief explanations."
        ),
        expected_output="A bullet-point list of 3-5 key facts about the topic.",
        agent=researcher,
    )

    write_task = Task(
        description=(
            "Take the research findings and write a 2-3 paragraph summary "
            "suitable for a technical audience. Include a 'Key takeaways' section."
        ),
        expected_output="A structured 2-3 paragraph summary with key takeaways.",
        agent=writer,
        context=[research_task],
    )

    return Crew(
        agents=[researcher, writer],
        tasks=[research_task, write_task],
        process=Process.sequential,
        verbose=True,
    )


async def run_research_crew(topic: str, user: dict) -> str:
    """Run the research crew asynchronously without blocking the event loop."""
    crew = _build_research_crew(topic=topic, user_name=user.get("name", "unknown"))
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        partial(crew.kickoff, inputs={"topic": topic}),
    )
    return str(result)


# ── Summary crew ──────────────────────────────────────────────────────────────

def _build_summary_crew(text: str) -> Crew:
    analyst = Agent(
        role="Content Analyst",
        goal="Produce a concise, accurate summary of the provided text",
        backstory=(
            "You are an expert at distilling long documents into clear summaries "
            "without losing important nuance."
        ),
        verbose=True,
    )

    summarise_task = Task(
        description=(
            f"Summarise the following text in 3-5 sentences:\n\n{text[:2000]}"
        ),
        expected_output="A 3-5 sentence summary capturing the main points.",
        agent=analyst,
    )

    return Crew(
        agents=[analyst],
        tasks=[summarise_task],
        process=Process.sequential,
        verbose=True,
    )


async def run_summary_crew(text: str, user: dict) -> str:
    crew = _build_summary_crew(text=text)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,
        partial(crew.kickoff, inputs={"text": text}),
    )
    return str(result)
