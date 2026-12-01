import json
import re
import sqlite3
from datetime import date, datetime, time, timedelta
from pathlib import Path

import requests
import streamlit as st

DB_PATH = Path(__file__).with_name("productivity.db")
OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen2.5:0.5b"

st.set_page_config(
    page_title="Yenzo Productivity Assistant",
    page_icon="⚡",
    layout="wide",
)


def get_connection():
    return sqlite3.connect(DB_PATH)


def setup_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                due_date TEXT,
                completed INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)


def add_task(title, category, priority, due_date):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO tasks (title, category, priority, due_date) VALUES (?, ?, ?, ?)",
            (title, category, priority, due_date),
        )


def get_tasks():
    with get_connection() as conn:
        return conn.execute("""
            SELECT id, title, category, priority, due_date, completed
            FROM tasks
            ORDER BY completed ASC,
                     CASE priority
                       WHEN 'High' THEN 1
                       WHEN 'Medium' THEN 2
                       ELSE 3
                     END,
                     due_date ASC
        """).fetchall()


def set_task_completed(task_id, completed):
    with get_connection() as conn:
        conn.execute(
            "UPDATE tasks SET completed = ? WHERE id = ?",
            (1 if completed else 0, task_id),
        )


def delete_task(task_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))


def add_note(title, body):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO notes (title, body, created_at) VALUES (?, ?, ?)",
            (title, body, date.today().isoformat()),
        )


def get_notes():
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, title, body, created_at FROM notes ORDER BY id DESC"
        ).fetchall()


def delete_note(note_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))


STREAMLIT_TROUBLESHOOTING_SKILL = """
You are helping a beginner troubleshoot a Python app built with Streamlit.
When the user shares an error:
1. Read the complete error and traceback before suggesting a fix.
2. Identify the exact failing file, line, API, and invalid value when shown.
3. Prefer fixes supported by the installed library version and the error message.
4. Do not guess at unsupported parameters or invent APIs.
5. Explain the cause in simple language, then give the smallest safe code change.
6. Preserve existing app features and never suggest deleting productivity.db.
7. If a version-specific detail is uncertain, ask the user to check the installed
   version or consult the matching official documentation.
Useful Streamlit reminder: st.date_input format accepts only documented numeric
patterns such as YYYY/MM/DD, DD/MM/YYYY, MM/DD/YYYY, YYYY-MM-DD, DD-MM-YYYY,
and MM-DD-YYYY (plus the corresponding dot-separated patterns). It does not
accept month-name patterns such as MMM DD, YYYY.
"""


def ask_local_ai(messages):
    """Send the conversation and project troubleshooting guidance to local Ollama."""
    model_messages = [
        {"role": "system", "content": STREAMLIT_TROUBLESHOOTING_SKILL},
        *messages,
    ]
    response = requests.post(
        OLLAMA_CHAT_URL,
        json={
            "model": OLLAMA_MODEL,
            "messages": model_messages,
            "stream": False,
        },
        timeout=180,
    )
    response.raise_for_status()
    return response.json()["message"]["content"]


def suggest_task_with_ai(request_text):
    """Ask the local model to turn a sentence into a task draft."""
    today = date.today().isoformat()
    messages = [
        {
            "role": "system",
            "content": (
                "Convert the user's request into ONE task suggestion. "
                "Return only valid JSON with exactly these keys: "
                "title, category, priority, due_date. "
                "category must be one of Personal, School, Coding, "
                "Content creation, Other. priority must be High, Medium, or Low. "
                "due_date must be YYYY-MM-DD or null. "
                "Use the current date to interpret relative dates. "
                "If no due date is stated, use null. "
                "Do not invent a deadline. Keep the title short."
            ),
        },
        {
            "role": "user",
            "content": f"Current date: {today}. Task request: {request_text}",
        },
    ]
    raw = ask_local_ai(messages)
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError("The AI did not return a valid task draft. Try rephrasing.")
    data = json.loads(match.group(0))

    title = str(data.get("title", "")).strip()
    category = data.get("category", "Other")
    priority = data.get("priority", "Medium")
    due_date = data.get("due_date")

    allowed_categories = [
        "Personal", "School", "Coding", "Content creation", "Other"
    ]
    if not title:
        raise ValueError("The AI returned an empty task title.")
    if category not in allowed_categories:
        category = "Other"
    if priority not in ["High", "Medium", "Low"]:
        priority = "Medium"
    if due_date in ("", "null", "None", None):
        due_date = None
    else:
        try:
            due_date = datetime.strptime(str(due_date), "%Y-%m-%d").date().isoformat()
        except ValueError:
            due_date = None

    return {
        "title": title,
        "category": category,
        "priority": priority,
        "due_date": due_date,
    }


setup_database()

st.title("⚡ Yenzo Productivity Assistant")
st.caption("Your personal dashboard for tasks, notes, daily progress, and local AI.")

tasks = get_tasks()
total = len(tasks)
completed = sum(1 for task in tasks if task[5] == 1)
remaining = total - completed
progress = completed / total if total else 0

m1, m2, m3 = st.columns(3)
m1.metric("Total tasks", total)
m2.metric("Completed", completed)
m3.metric("Still to do", remaining)
st.progress(progress, text=f"{round(progress * 100)}% complete")

st.divider()

task_tab, planner_tab, weekly_tab, notes_tab, chat_tab, about_tab = st.tabs(
    [
        "✅ Tasks",
        "📅 AI Daily Planner",
        "🗓️ Weekly Planner",
        "📝 Notes",
        "🤖 AI Chat",
        "ℹ️ About",
    ]
)

with task_tab:
    st.subheader("🤖 Create a task with AI")
    st.caption("Describe what you need to do. The AI will prepare a draft, but it will NOT save anything until you confirm.")
    with st.form("ai_task_form", clear_on_submit=True):
        ai_task_request = st.text_input(
            "What do you need to do?",
            placeholder="Example: Finish editing my Roblox video by Friday",
        )
        generate_draft = st.form_submit_button("Prepare task", type="primary")

    if generate_draft:
        if not ai_task_request.strip():
            st.warning("Describe the task first.")
        else:
            with st.spinner("Qwen is preparing a task suggestion..."):
                try:
                    st.session_state["task_draft"] = suggest_task_with_ai(
                        ai_task_request.strip()
                    )
                except requests.exceptions.ConnectionError:
                    st.error("Couldn't connect to Ollama. Make sure Ollama is running.")
                except requests.exceptions.Timeout:
                    st.error("The model took too long. Try a shorter request.")
                except (requests.exceptions.RequestException, ValueError, json.JSONDecodeError) as error:
                    st.error(f"Couldn't prepare the task: {error}")

    if st.session_state.get("task_draft"):
        draft = st.session_state["task_draft"]
        st.markdown("#### Review your task")
        with st.form("confirm_ai_task_form"):
            edited_title = st.text_input("Task name", value=draft["title"])
            category_options = ["Personal", "School", "Coding", "Content creation", "Other"]
            edited_category = st.selectbox(
                "Category",
                category_options,
                index=category_options.index(draft["category"]),
            )
            priority_options = ["Medium", "High", "Low"]
            edited_priority = st.selectbox(
                "Priority",
                priority_options,
                index=priority_options.index(draft["priority"]),
            )
            has_due_date = st.checkbox(
                "Set a due date",
                value=draft["due_date"] is not None,
            )
            edited_due_date = st.date_input(
                "Due date",
                value=(
                    date.fromisoformat(draft["due_date"])
                    if draft["due_date"]
                    else date.today()
                ),
                disabled=not has_due_date,
            )
            confirm_task = st.form_submit_button("Confirm and save task", type="primary")
            discard_task = st.form_submit_button("Discard draft")

        if confirm_task:
            if not edited_title.strip():
                st.warning("Enter a task name before saving.")
            else:
                final_due_date = edited_due_date.isoformat() if has_due_date else None
                add_task(
                    edited_title.strip(),
                    edited_category,
                    edited_priority,
                    final_due_date,
                )
                st.session_state.pop("task_draft", None)
                st.success("Task saved!")
                st.rerun()
        elif discard_task:
            st.session_state.pop("task_draft", None)
            st.info("Task draft discarded.")
            st.rerun()

    st.divider()
    st.subheader("Add a task manually")
    with st.form("add_task_form", clear_on_submit=True):
        title = st.text_input("Task name", placeholder="Example: Finish my Python project")
        c1, c2, c3 = st.columns(3)
        category = c1.selectbox(
            "Category",
            ["Personal", "School", "Coding", "Content creation", "Other"],
        )
        priority = c2.selectbox("Priority", ["Medium", "High", "Low"])
        due = c3.date_input("Due date", value=date.today())
        submitted = st.form_submit_button(
            "Add task", type="primary", use_container_width=True
        )

        if submitted:
            if title.strip():
                add_task(title.strip(), category, priority, due.isoformat())
                st.success("Task added.")
                st.rerun()
            else:
                st.warning("Enter a task name first.")

    st.subheader("Your task list")
    filter_choice = st.radio(
        "Show",
        ["All", "Active", "Completed"],
        horizontal=True,
        label_visibility="collapsed",
    )

    visible_tasks = tasks
    if filter_choice == "Active":
        visible_tasks = [task for task in tasks if task[5] == 0]
    elif filter_choice == "Completed":
        visible_tasks = [task for task in tasks if task[5] == 1]

    if not visible_tasks:
        st.info("Nothing here yet. Add a task above to get started.")
    else:
        for task_id, task_title, category, priority, due_date, is_done in visible_tasks:
            with st.container(border=True):
                left, middle, right = st.columns([0.08, 0.72, 0.20])
                checked = left.checkbox(
                    "Complete",
                    value=bool(is_done),
                    key=f"task_{task_id}",
                    label_visibility="collapsed",
                )
                if checked != bool(is_done):
                    set_task_completed(task_id, checked)
                    st.rerun()

                label = f"~~{task_title}~~" if is_done else f"**{task_title}**"
                middle.markdown(label)
                middle.caption(
                    f"{category} · {priority} priority · Due {due_date}"
                )
                if right.button("Delete", key=f"delete_task_{task_id}"):
                    delete_task(task_id)
                    st.rerun()


with planner_tab:
    st.subheader("📅 Your AI Daily Plan")
    st.caption(
        "Choose when you want to start and how much time you have. "
        "The planner orders your tasks and builds a timed schedule."
    )

    unfinished_tasks = [task for task in get_tasks() if task[5] == 0]

    if not unfinished_tasks:
        st.info("You have no unfinished tasks. Add a task in the Tasks tab first.")
    else:
        st.write(f"You have **{len(unfinished_tasks)} unfinished task(s)**.")
        with st.expander("View tasks included in the plan"):
            for _, task_title, category, priority, due_date, _ in unfinished_tasks:
                due_label = due_date if due_date else "No due date"
                st.write(
                    f"- **{task_title}** — {category}, {priority} priority, {due_label}"
                )

        st.markdown("#### Set up your study/work session")
        setup_col1, setup_col2 = st.columns(2)
        start_time = setup_col1.time_input(
            "What time will you start?",
            value=time(16, 0),
            step=300,
        )
        available_minutes = setup_col2.number_input(
            "How much time do you have? (minutes)",
            min_value=15,
            max_value=600,
            value=120,
            step=15,
        )

        setting_col1, setting_col2 = st.columns(2)
        work_minutes = setting_col1.number_input(
            "Work time per task (minutes)",
            min_value=15,
            max_value=90,
            value=30,
            step=5,
        )
        break_minutes = setting_col2.number_input(
            "Break between tasks (minutes)",
            min_value=0,
            max_value=20,
            value=5,
            step=5,
        )

        if st.button(
            "Generate my daily plan",
            type="primary",
            use_container_width=True,
        ):
            today = date.today()
            priority_rank = {"High": 0, "Medium": 1, "Low": 2}

            def task_sort_key(task):
                due_value = task[4]
                if due_value:
                    try:
                        due_day = date.fromisoformat(due_value)
                        overdue_rank = 0 if due_day < today else 1
                    except ValueError:
                        due_day = date.max
                        overdue_rank = 1
                else:
                    due_day = date.max
                    overdue_rank = 1

                return (
                    overdue_rank,
                    priority_rank.get(task[3], 2),
                    due_day,
                    task[0],
                )

            ordered_tasks = sorted(unfinished_tasks, key=task_sort_key)
            current_time = datetime.combine(today, start_time)
            remaining_minutes = int(available_minutes)
            scheduled = []
            not_scheduled = []

            for task in ordered_tasks:
                if remaining_minutes < int(work_minutes):
                    not_scheduled.append(task)
                    continue

                task_start = current_time
                task_end = task_start + timedelta(minutes=int(work_minutes))
                scheduled.append((task, task_start, task_end))
                current_time = task_end
                remaining_minutes -= int(work_minutes)

                if remaining_minutes >= int(break_minutes):
                    current_time += timedelta(minutes=int(break_minutes))
                    remaining_minutes -= int(break_minutes)

            # Generate a schedule-based tip locally so it is fast and cannot
            # invent deadlines or contradict the selected start time.
            if scheduled:
                first_task_title = scheduled[0][0][1]
                focus_tip = (
                    f"Begin with “{first_task_title}” at "
                    f"{scheduled[0][1].strftime('%I:%M %p')}. "
                    f"Focus for {int(work_minutes)} minutes, then take a "
                    f"{int(break_minutes)}-minute break before the next task."
                    if int(break_minutes) > 0
                    else (
                        f"Begin with “{first_task_title}” at "
                        f"{scheduled[0][1].strftime('%I:%M %p')} and focus "
                        f"for {int(work_minutes)} minutes without switching tasks."
                    )
                )
            else:
                focus_tip = (
                    "Increase your available time or shorten the work block "
                    "to fit at least one task into this session."
                )

            st.session_state["timed_daily_plan"] = {
                "scheduled": scheduled,
                "not_scheduled": not_scheduled,
                "focus_tip": focus_tip,
                "start_time": start_time.strftime("%H:%M"),
                "available_minutes": int(available_minutes),
                "work_minutes": int(work_minutes),
                "break_minutes": int(break_minutes),
            }

        plan = st.session_state.get("timed_daily_plan")
        if plan:
            st.markdown("### Your schedule")
            st.caption(
                f"Starting at {plan['start_time']} · "
                f"{plan['available_minutes']} minutes available · "
                f"{plan['work_minutes']} minutes per task"
            )

            if plan["scheduled"]:
                for index, (task, task_start, task_end) in enumerate(plan["scheduled"], start=1):
                    task_id, task_title, category, priority, due_date, _ = task
                    time_label = (
                        f"{task_start.strftime('%I:%M %p')} – "
                        f"{task_end.strftime('%I:%M %p')}"
                    )
                    with st.container(border=True):
                        st.markdown(f"**{index}. {task_title}**")
                        st.write(f"🕒 {time_label}")
                        st.caption(f"{category} · {priority} priority")
                        if due_date:
                            try:
                                due_day = date.fromisoformat(due_date)
                                if due_day < date.today():
                                    st.warning(f"Overdue — due {due_date}")
                                else:
                                    st.caption(f"Due: {due_date}")
                            except ValueError:
                                st.caption(f"Due: {due_date}")

                    if index < len(plan["scheduled"]) and plan["break_minutes"] > 0:
                        st.caption(f"☕ Take a {plan['break_minutes']}-minute break.")

                st.success(f"Next task: **{plan['scheduled'][0][0][1]}**")
            else:
                st.info(
                    "There isn't enough time for a full work block. "
                    "Increase your available time or reduce the work time per task."
                )

            if plan["not_scheduled"]:
                st.markdown("#### Tasks for another session")
                for task in plan["not_scheduled"]:
                    st.write(f"- {task[1]} ({task[3]} priority)")

            st.markdown("#### Focus tip")
            st.write(plan["focus_tip"])
            st.caption("Generated from your schedule settings; no extra AI request needed.")
            st.caption(
                "This schedule is a suggestion. Your saved tasks have not been "
                "edited, completed, or deleted."
            )


with weekly_tab:
    st.subheader("🗓️ Your Weekly Planner")
    st.caption(
        "See where your unfinished tasks fit over the next seven days. "
        "Tasks with due dates are placed on their due date; other tasks are "
        "spread across the week. Nothing is changed in your task list."
    )

    weekly_tasks = [task for task in get_tasks() if task[5] == 0]
    week_start = st.date_input(
        "Choose the first day of your 7-day plan",
        value=date.today(),
        format="YYYY/MM/DD",
        key="weekly_start_date",
    )
    week_days = [week_start + timedelta(days=offset) for offset in range(7)]
    week_end = week_days[-1]

    if not weekly_tasks:
        st.info("You have no unfinished tasks. Add tasks in the Tasks tab first.")
    else:
        priority_rank = {"High": 0, "Medium": 1, "Low": 2}
        day_assignments = {day: [] for day in week_days}
        later_tasks = []
        undated_tasks = []

        for task in weekly_tasks:
            due_value = task[4]
            if due_value:
                try:
                    due_day = date.fromisoformat(due_value)
                except ValueError:
                    undated_tasks.append(task)
                    continue

                if due_day < week_start:
                    # Overdue tasks are surfaced on the first day of this plan.
                    day_assignments[week_start].append((task, "Overdue"))
                elif due_day <= week_end:
                    day_assignments[due_day].append((task, "Due that day"))
                else:
                    later_tasks.append(task)
            else:
                undated_tasks.append(task)

        # Place tasks without due dates on the currently lightest day.
        # Higher-priority tasks are placed first.
        undated_tasks.sort(
            key=lambda task: (priority_rank.get(task[3], 2), task[0])
        )
        for task in undated_tasks:
            lightest_day = min(
                week_days,
                key=lambda day: (
                    len(day_assignments[day]),
                    sum(
                        priority_rank.get(item[0][3], 2) == 0
                        for item in day_assignments[day]
                    ),
                    day,
                ),
            )
            day_assignments[lightest_day].append((task, "No due date"))

        total_assigned = sum(len(items) for items in day_assignments.values())
        st.write(
            f"**{total_assigned} task(s)** planned from "
            f"{week_start.strftime('%b %d')} to {week_end.strftime('%b %d')}."
        )

        for day in week_days:
            day_items = day_assignments[day]
            with st.container(border=True):
                st.markdown(f"**{day.strftime('%A, %B %d')}**")
                if not day_items:
                    st.caption("No tasks planned. Keep this day flexible.")
                else:
                    for task, reason in sorted(
                        day_items,
                        key=lambda item: (
                            priority_rank.get(item[0][3], 2),
                            item[0][1].lower(),
                        ),
                    ):
                        _, task_title, category, priority, due_date, _ = task
                        st.markdown(f"- **{task_title}**")
                        st.caption(
                            f"{category} · {priority} priority · {reason}"
                        )

        if later_tasks:
            st.markdown("#### Due after this 7-day plan")
            for task in sorted(
                later_tasks,
                key=lambda item: (item[4] or "", priority_rank.get(item[3], 2)),
            ):
                st.write(f"- **{task[1]}** — due {task[4]} · {task[3]} priority")

        st.caption(
            "This is a suggested distribution, not a calendar booking. "
            "You can change task dates in the Tasks tab. Completed tasks are "
            "not included, and this planner does not edit or save assignments."
        )


with notes_tab:
    st.subheader("Quick notes")
    with st.form("add_note_form", clear_on_submit=True):
        note_title = st.text_input("Note title", placeholder="Example: Video ideas")
        note_body = st.text_area(
            "Your note",
            placeholder="Write something you want to remember...",
        )
        saved = st.form_submit_button("Save note", type="primary")
        if saved:
            if note_title.strip() and note_body.strip():
                add_note(note_title.strip(), note_body.strip())
                st.success("Note saved.")
                st.rerun()
            else:
                st.warning("Add both a title and some note text.")

    st.subheader("Saved notes")
    notes = get_notes()
    if not notes:
        st.info("Your saved notes will appear here.")
    else:
        for note_id, note_title, note_body, created_at in notes:
            with st.expander(f"{note_title} · {created_at}"):
                st.write(note_body)
                if st.button("Delete note", key=f"delete_note_{note_id}"):
                    delete_note(note_id)
                    st.rerun()

with chat_tab:
    st.subheader("Chat with your local AI")
    st.caption(
        f"Powered by {OLLAMA_MODEL}. Your messages are sent to Ollama running "
        "on this Mac, not to an online AI service."
    )

    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    if st.button("Clear chat", key="clear_ai_chat"):
        st.session_state.chat_messages = []
        st.rerun()

    for message in st.session_state.chat_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask your local AI something...")
    if prompt:
        st.session_state.chat_messages.append(
            {"role": "user", "content": prompt}
        )
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Qwen is thinking..."):
                try:
                    answer = ask_local_ai(st.session_state.chat_messages)
                    st.markdown(answer)
                    st.session_state.chat_messages.append(
                        {"role": "assistant", "content": answer}
                    )
                except requests.exceptions.ConnectionError:
                    st.error(
                        "I couldn't reach Ollama. Make sure Ollama is running "
                        "on this Mac, then try again."
                    )
                except requests.exceptions.Timeout:
                    st.error(
                        "The local model took too long to respond. Please try "
                        "a shorter message and try again."
                    )
                except (requests.exceptions.RequestException, KeyError, ValueError) as error:
                    st.error(f"Something went wrong while contacting Ollama: {error}")

with about_tab:
    st.subheader("About this project")
    st.write(
        "Yenzo Productivity Assistant is a beginner-friendly Python project. "
        "It stores tasks and notes in a local SQLite database on your computer."
    )
    st.markdown("""
    **Features**
    - Add, complete, filter, and delete tasks
    - Set categories, priorities, and due dates
    - Save and delete quick notes
    - Track your task completion progress
    - Chat with a local Qwen AI model through Ollama
    - Turn natural-language requests into task drafts and approve before saving
    - Generate a daily plan from unfinished tasks without changing them
    - Distribute unfinished tasks across a seven-day weekly view
    - Keep tasks and notes locally in `productivity.db`

    **Privacy:** Tasks and notes remain in the local SQLite database. AI chat
    messages are sent to your local Ollama server on this Mac.
    """)
    st.caption("Built with Python, Streamlit, SQLite, Requests, and Ollama.")
