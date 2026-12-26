from datetime import datetime
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage, AIMessage
from calendar_tools import book_event, cancel_event, check_event, daily_report, TZ

load_dotenv()  

tools = [book_event, cancel_event, check_event, daily_report]
tools_by_name = {t.name: t for t in tools}

llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")
llm_with_tools = llm.bind_tools(tools)

MAX_ROUNDS = 5

def new_conversation() -> list:
    today = datetime.now(TZ).strftime("%A, %Y-%m-%d")
    return [
        SystemMessage(
            content=f"You are a calendar assistant. Today is {today}. "
            "The timezone is Asia/Beirut. Use the tools to manage the user's Google Calendar. "
            "Before cancelling an event, show it to the user and ask them to confirm."
        )
    ]

def chat(user_input: str, messages: list) -> str:
    previous_turn = []
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            break
        previous_turn.append(message)

    messages.append(HumanMessage(content=user_input))

    for _ in range(MAX_ROUNDS):
        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if not response.tool_calls:
            return response.text

        for call in response.tool_calls:
            args = call["args"]
            if call["name"] == "cancel_event" and not any(
                isinstance(m, ToolMessage) and f"Confirm cancellation (ID: {args.get('event_id')})" in m.content
                for m in previous_turn
            ):
                args = {**args, "confirmed": False}

            try:
                result = tools_by_name[call["name"]].invoke(args)
            except Exception as e:
                result = f"Error: {e}"
            messages.append(ToolMessage(content=result, tool_call_id=call["id"]))

    reply = "Sorry, I couldn't finish that request. Please try rephrasing it."
    messages.append(AIMessage(content=reply))
    return reply
