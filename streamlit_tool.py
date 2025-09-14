import uuid
import streamlit as st
from typing import List
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage

from langgraph_tool_backend import chatbot as chat_graph, retrieve_all_threads, delete_thread_from_db



def get_or_create_thread_id() -> str:
    # Initialize session state
    if "thread_ids" not in st.session_state:
        st.session_state["thread_ids"] = []
    if "thread_titles" not in st.session_state:
        st.session_state["thread_titles"] = {}
    
    # Fetch all threads from database on first load
    if "db_loaded" not in st.session_state:
        st.session_state["db_loaded"] = True
        try:
            db_threads = retrieve_all_threads()
            # Add database threads to session state if not already present
            for db_thread in db_threads:
                if db_thread not in st.session_state["thread_ids"]:
                    st.session_state["thread_ids"].append(db_thread)
                    # Generate title for existing threads
                    if db_thread not in st.session_state["thread_titles"]:
                        # Try to get first message preview for title
                        messages = fetch_messages_for_thread(db_thread)
                        if messages and len(messages) > 0:
                            first_human_msg = next((m for m in messages if m.type == "human"), None)
                            if first_human_msg:
                                content = str(first_human_msg.content)
                                preview = content[:30] + "..." if len(content) > 30 else content
                                st.session_state["thread_titles"][db_thread] = preview
                            else:
                                st.session_state["thread_titles"][db_thread] = f"Chat {db_thread[:6]}"
                        else:
                            st.session_state["thread_titles"][db_thread] = f"Chat {db_thread[:6]}"
            
            # If we have existing threads in DB, select the most recent one
            if st.session_state["thread_ids"] and "thread_id" not in st.session_state:
                st.session_state["thread_id"] = st.session_state["thread_ids"][0]
                
        except Exception as e:
            st.warning(f"Could not load chat history from database: {e}")
    
    # Only create a new thread if no thread exists at all
    if "thread_id" not in st.session_state:
        # Check if we have any threads loaded
        if st.session_state["thread_ids"]:
            # Use the first available thread
            st.session_state["thread_id"] = st.session_state["thread_ids"][0]
        else:
            # No threads exist, create a new one
            st.session_state["thread_id"] = uuid.uuid4().hex
            st.session_state["thread_ids"].insert(0, st.session_state["thread_id"])  # newest first
            # Default friendly name
            st.session_state["thread_titles"][st.session_state["thread_id"]] = f"Chat {st.session_state['thread_id'][:6]}"
    
    # Ensure current thread is tracked
    if st.session_state["thread_id"] not in st.session_state["thread_ids"]:
        st.session_state["thread_ids"].insert(0, st.session_state["thread_id"])  # de-duplicated add
    # Ensure it has a title
    st.session_state["thread_titles"].setdefault(
        st.session_state["thread_id"], f"Chat {st.session_state['thread_id'][:6]}"
    )
    return st.session_state["thread_id"]


def reset_thread() -> None:
    new_id = uuid.uuid4().hex
    st.session_state["thread_id"] = new_id
    if "thread_ids" not in st.session_state:
        st.session_state["thread_ids"] = []
    # Insert newest first
    st.session_state["thread_ids"].insert(0, new_id)
    # Default title for the new chat
    if "thread_titles" not in st.session_state:
        st.session_state["thread_titles"] = {}
    st.session_state["thread_titles"].setdefault(new_id, f"Chat {new_id[:6]}")


def fetch_messages_for_thread(thread_id: str) -> List[BaseMessage]:
    try:
        state = chat_graph.get_state({"configurable": {"thread_id": thread_id}})
    except Exception:
        return []
    if not state or not getattr(state, "values", None):
        return []
    messages = state.values.get("messages", [])
    return messages or []


def delete_thread(thread_id: str) -> None:
    # Delete the thread directly from the SQLite database
    success = delete_thread_from_db(thread_id)
    
    if success:
        st.success(f"Thread deleted from database", icon="✅")
    else:
        st.warning("Could not delete thread from database, but removed from UI")
    
    # Remove from local thread history
    existing = st.session_state.get("thread_ids", [])
    remaining = [tid for tid in existing if tid != thread_id]
    st.session_state["thread_ids"] = remaining
    # Remove friendly name
    titles = st.session_state.get("thread_titles", {})
    if thread_id in titles:
        del titles[thread_id]

    # If we deleted the active thread, switch to another or create a new one
    if st.session_state.get("thread_id") == thread_id:
        if remaining:
            st.session_state["thread_id"] = remaining[0]
        else:
            new_id = uuid.uuid4().hex
            st.session_state["thread_id"] = new_id
            st.session_state["thread_ids"] = [new_id]
            st.session_state.setdefault("thread_titles", {})[new_id] = f"Chat {new_id[:6]}"


def select_thread(thread_id: str) -> None:
    if thread_id:
        st.session_state["thread_id"] = thread_id


def start_rename_thread(thread_id: str) -> None:
    st.session_state["editing_tid"] = thread_id
    st.session_state["open_menu_tid"] = None


def cancel_rename_thread() -> None:
    st.session_state["editing_tid"] = None
    st.session_state["open_menu_tid"] = None


def commit_rename_thread() -> None:
    tid = st.session_state.get("_editing_tid")
    title = st.session_state.get("_editing_title", "").strip()
    if tid:
        if not title:
            title = f"Chat {tid[:6]}"
        st.session_state.setdefault("thread_titles", {})[tid] = title
        # Clear edit state
        cancel_rename_thread()


def commit_title_from_input(tid: str, input_key: str) -> None:
    title = st.session_state.get(input_key, "").strip()
    if not title:
        title = f"Chat {tid[:6]}"
    st.session_state.setdefault("thread_titles", {})[tid] = title
    # Close editing/menu; Streamlit will rerun automatically
    st.session_state["open_menu_tid"] = None
    st.session_state["editing_tid"] = None


def display_chat_history(messages: List[BaseMessage], thread_id: str) -> None:
    for m in messages:
        # Only render human and AI messages, skip tool messages
        if m.type == "human":
            # User message on the right
            col1, col2 = st.columns([1, 3])
            with col2:
                with st.chat_message("user"):
                    st.write(m.content)
        elif m.type == "ai":
            # Skip any AI messages that are tool calls (no content)
            if not hasattr(m, "content") or not m.content:
                continue
                
            # Skip messages with tool_calls
            if hasattr(m, "tool_calls") and m.tool_calls:
                continue
                
            # AI message on the left
            col1, col2 = st.columns([3, 1])
            with col1:
                with st.chat_message("assistant"):
                    st.write(m.content)


def stream_only_ai_content(thread_id: str, prompt: str, recursion_limit: int, status_holder: dict):
    try:
        for message_chunk, metadata in chat_graph.stream(
            {"messages": [HumanMessage(content=prompt)]},
            config={
                "configurable": {"thread_id": thread_id},
                "recursion_limit": int(recursion_limit),
                "metadata": {"thread_id": thread_id},
                "run_name": "chat_turn",
            },
            stream_mode="messages"
            ):
            # Lazily create & update the SAME status container when any tool runs
            if isinstance(message_chunk, ToolMessage):
                tool_name = getattr(message_chunk, "name", "tool")
                if status_holder["box"] is None:
                    status_holder["box"] = st.status(
                        f"🔧 Using `{tool_name}` …", expanded=True
                    )
                else:
                    status_holder["box"].update(
                        label=f"🔧 Using `{tool_name}` …",
                        state="running",
                        expanded=True,
                    )
            # Stream ONLY assistant tokens
            if isinstance(message_chunk, AIMessage):
                yield message_chunk.content
            
    except Exception as e:
        yield f"Streaming error: {str(e)}"




def main() -> None:
    st.set_page_config(page_title="LangGraph Chatbot", page_icon="💬")
    
    # Custom CSS for better chat layout
    st.markdown("""
    <style>
    /* Center the title */
    h1 {
        text-align: center;
        padding-top: 1rem;
        padding-bottom: 2rem;
    }
    
    /* Adjust chat message containers */
    .stChatMessage {
        border-radius: 20px;
        margin: 5px 0;
    }
    
    /* Style user messages */
    [data-testid="chatAvatarIcon-user"] {
        background-color: #007AFF;
    }
    
    /* Style assistant messages */
    [data-testid="chatAvatarIcon-assistant"] {
        background-color: #34C759;
    }
    
    /* Adjust chat input */
    .stChatInput {
        border-radius: 25px;
    }
    </style>
    """, unsafe_allow_html=True)
    
    st.title("LangGraph Chatbot 💬")

    thread_id = get_or_create_thread_id()

    # Sidebar controls
    with st.sidebar:
        recursion_limit = st.slider(
            "Recursion limit",
            min_value=1,
            max_value=25,
            value=25,
            step=1,
            help="Maximum steps LangGraph can take when tool-calling chains loop",
        )
        
        # New chat button
        st.button("New chat", on_click=reset_thread, use_container_width=True, type="primary")
        
        st.divider()
        
        # Refresh and title
        cols = st.columns([3, 1])
        with cols[0]:
            st.subheader("Chats")
        with cols[1]:
            if st.button("🔄", help="Refresh from database"):
                # Clear the db_loaded flag to force reload
                if "db_loaded" in st.session_state:
                    del st.session_state["db_loaded"]
                st.rerun()
        thread_options = st.session_state.get("thread_ids", [])
        if not thread_options:
            thread_options = [thread_id]

        # Track which menu is open
        if "open_menu_tid" not in st.session_state:
            st.session_state["open_menu_tid"] = None

        def toggle_menu(tid: str) -> None:
            current = st.session_state.get("open_menu_tid")
            st.session_state["open_menu_tid"] = None if current == tid else tid

        for tid in thread_options:
            is_current = tid == thread_id
            title = st.session_state.get("thread_titles", {}).get(tid, f"Chat {tid[:6]}")

            cols = st.columns([0.85, 0.15])
            with cols[0]:
                if st.session_state.get("editing_tid") == tid:
                    st.text_input(
                        "Title",
                        value=title,
                        key=f"title_input_{tid}",
                        on_change=commit_title_from_input,
                        args=(tid, f"title_input_{tid}"),
                    )
                else:
                    label = f"{title}"
                    st.button(
                        label,
                        key=f"select_{tid}",
                        on_click=select_thread,
                        args=(tid,),
                        use_container_width=True,
                        type=("primary" if is_current else "secondary"),
                    )
            with cols[1]:
                st.button(
                    "⋯",
                    key=f"menu_{tid}",
                    on_click=toggle_menu,
                    args=(tid,),
                    use_container_width=True,
                )

            # Inline menu without dropdown carets; appears below the row
            if st.session_state.get("open_menu_tid") == tid and st.session_state.get("editing_tid") != tid:
                mcols = st.columns(2)
                with mcols[0]:
                    st.button(
                        "✏️",
                        key=f"rename_{tid}",
                        help="Rename chat",
                        on_click=start_rename_thread,
                        args=(tid,),
                        use_container_width=True,
                    )
                with mcols[1]:
                    st.button(
                        "🗑️",
                        key=f"delete_{tid}",
                        help="Delete chat",
                        type="secondary",
                        on_click=delete_thread,
                        args=(tid,),
                        use_container_width=True,
                    )

    messages = fetch_messages_for_thread(thread_id)
    display_chat_history(messages, thread_id)

    if prompt := st.chat_input("Type your message..."):
        # User message on the right
        col1, col2 = st.columns([1, 3])
        with col2:
            with st.chat_message("user"):
                st.write(prompt)

        # AI response on the left with streaming
        col1, col2 = st.columns([3, 1])
        with col1:
            with st.chat_message("assistant"):
                status_holder = {"box": None}
                ai_message = st.write_stream(
                    stream_only_ai_content(thread_id=thread_id, prompt=prompt, recursion_limit=recursion_limit, status_holder=status_holder)
                )
                
                # Finalize only if a tool was actually used
                if status_holder["box"] is not None:
                    status_holder["box"].update(
                        label="✅ Tool finished", state="complete", expanded=False
                    )



if __name__ == "__main__":
    main()


