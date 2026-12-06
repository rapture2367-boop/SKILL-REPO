---
name: autonomous-agents
description: "Autonomous agents are AI systems that can independently decompose goals, plan actions, execute tools, and self-correct without constant human guidance. The challenge isn't making them capable - it's making them reliable. Use for agent loops (ReAct, Plan-Execute), goal decomposition, reflection patterns, and production reliability."
category: AI & Agents
source: antigravity
tags: [react, node, api, claude, ai, agent, llm, gpt, automation, workflow]
url: https://github.com/sickn33/antigravity-awesome-skills/tree/main/skills/autonomous-agents
---

# Autonomous Agents

Autonomous agents are AI systems that can independently decompose goals,
plan actions, execute tools, and self-correct without constant human guidance.
The challenge isn't making them capable - it's making them reliable. Every
extra decision multiplies failure probability.

This skill covers agent loops (ReAct, Plan-Execute), goal decomposition,
reflection patterns, and production reliability. Key insight: compounding
error rates kill autonomous agents. A 95% success rate per step drops to
60% by step 10. Build for reliability first, autonomy second.

2025 lesson: The winners are constrained, domain-specific agents with clear
boundaries, not "autonomous everything." Treat AI outputs as proposals,
not truth.

## Principles

- Reliability over autonomy - every step compounds error probability
- Constrain scope - domain-specific beats general-purpose
- Treat outputs as proposals, not truth
- Build guardrails before expanding capabilities
- Human-in-the-loop for critical decisions is non-negotiable
- Log everything - every action must be auditable
- Fail safely with rollback, not silently with corruption

## Capabilities

- autonomous-agents
- agent-loops
- goal-decomposition
- self-correction
- reflection-patterns
- react-pattern
- plan-execute
- agent-reliability
- agent-guardrails

## Scope

- multi-agent-systems → multi-agent-orchestration
- tool-building → agent-tool-builder
- memory-systems → agent-memory-systems
- workflow-orchestration → workflow-automation

## Tooling

### Frameworks

- LangGraph - When: Production agents with state management Note: 1.0 released Oct 2025, checkpointing, human-in-loop
- AutoGPT - When: Research/experimentation, open-ended exploration Note: Needs external guardrails for production
- CrewAI - When: Role-based agent teams Note: Good for specialized agent collaboration
- Claude Agent SDK - When: Anthropic ecosystem agents Note: Computer use, tool execution

### Patterns

- ReAct - When: Reasoning + Acting in alternating steps Note: Foundation for most modern agents
- Plan-Execute - When: Separate planning from execution Note: Better for complex multi-step tasks
- Reflection - When: Self-evaluation and correction Note: Evaluator-optimizer loop

## Patterns

Code below was verified against `langgraph` 1.2 / `langchain` 1.5 (offline, with a
fake model). APIs move quickly - re-check imports if versions differ.

### ReAct Agent Loop

Alternating reasoning and action steps.

**When to use**: Interactive problem-solving, tool use, exploration

The ReAct loop:

1. Thought: reason about what to do next
2. Action: choose and execute a tool
3. Observation: receive the result
4. Repeat until the goal is achieved

Key: explicit reasoning traces make debugging possible.

Note: in LangChain 1.x, `langchain.agents.create_react_agent` (text-prompt
version) no longer exists and `langgraph.prebuilt.create_react_agent` is
deprecated. Use `langchain.agents.create_agent`, which runs the ReAct loop on
LangGraph.

```python
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

agent = create_agent(
    model=ChatOpenAI(model="gpt-4o"),
    tools=tools,                    # list of @tool functions
    checkpointer=InMemorySaver(),   # durable state; swap for Postgres in prod
)

config = {
    "configurable": {"thread_id": "user-123"},  # state persistence per thread
    "recursion_limit": 10,  # step limit: raises GraphRecursionError on runaway loops
}
result = agent.invoke({"messages": [("user", query)]}, config)
```

Always catch `langgraph.errors.GraphRecursionError` and treat it as a failed
run (log, roll back, escalate to a human) rather than retrying blindly.

### Production Checkpointer (Postgres)

`PostgresSaver.from_conn_string` is a context manager, not a plain
constructor. Call `setup()` once to create tables. Requires
`pip install langgraph-checkpoint-postgres "psycopg[binary]"`.

```python
import os
from langgraph.checkpoint.postgres import PostgresSaver

with PostgresSaver.from_conn_string(os.environ["POSTGRES_URL"]) as checkpointer:
    checkpointer.setup()  # idempotent; creates checkpoint tables
    agent = create_agent(model=llm, tools=tools, checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "user-123"}, "recursion_limit": 10}
    result = agent.invoke({"messages": [("user", query)]}, config)
```

### Plan-Execute Pattern

Separate planning phase from execution.

**When to use**: Complex multi-step tasks, when full plan visibility matters

Two-phase approach:

1. Planning: decompose the goal into subtasks
2. Execution: execute subtasks, potentially re-plan

Advantages:

- Full visibility into the plan before execution
- Can validate/modify the plan with a human
- Cleaner separation of concerns

Disadvantages:

- Less adaptive to mid-task discoveries
- Plan may become stale

There is no prebuilt `create_plan_and_execute_agent` in LangGraph; build it
as a small graph. This skeleton has a hard step cap, which is the main
guardrail. Replace `planner` / `executor` bodies with LLM calls.

```python
import operator
from typing import Annotated, List, TypedDict

from langgraph.graph import END, START, StateGraph

MAX_STEPS = 10


class PlanState(TypedDict):
    objective: str
    plan: List[str]
    past_steps: Annotated[List[str], operator.add]
    step_count: int
    response: str


def planner(state: PlanState):
    # LLM call: "For the objective, create a numbered list of atomic steps."
    return {"plan": ["gather data", "analyze", "summarize"], "step_count": 0}


def executor(state: PlanState):
    step = state["plan"][0]
    # LLM + tools call: execute `step` given state["past_steps"]
    return {
        "plan": state["plan"][1:],
        "past_steps": [f"done: {step}"],
        "step_count": state["step_count"] + 1,
    }


def route(state: PlanState):
    if state["step_count"] >= MAX_STEPS or not state["plan"]:
        return "finish"
    return "execute"


def finish(state: PlanState):
    return {"response": "; ".join(state["past_steps"])}


graph = StateGraph(PlanState)
graph.add_node("plan", planner)
graph.add_node("execute", executor)
graph.add_node("finish", finish)
graph.add_edge(START, "plan")
graph.add_conditional_edges("plan", route, {"execute": "execute", "finish": "finish"})
graph.add_conditional_edges("execute", route, {"execute": "execute", "finish": "finish"})
graph.add_edge("finish", END)
app = graph.compile()

out = app.invoke({"objective": "write report", "past_steps": []})
```

To add human review, insert an approval step after `plan` (for example
`compile(interrupt_before=["execute"], checkpointer=...)`) so a person can
validate or edit the plan before anything runs.

### Reflection Pattern

Self-evaluation and correction (evaluator-optimizer loop): generate, critique
against explicit criteria, revise, with a bounded number of rounds. Treat the
critique as another proposal, and stop on a round cap rather than on the
model's own claim of success.

## Reliability Checklist

- Hard step/recursion cap on every loop; handle the failure path explicitly
- Log every thought, tool call, and observation for audit
- Human approval before irreversible or high-impact actions
- Narrow tool permissions; validate tool inputs and outputs
- Prefer rollback/compensation over silent partial completion
