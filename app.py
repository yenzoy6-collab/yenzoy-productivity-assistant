import sqlite3
from datetime import date
from pathlib import Path

import streamlit as st

DB_PATH = Path(__file__).with_name("productivity.db")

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

setup_database()

st.title("⚡ Yenzo Productivity Assistant")
st.caption("A simple personal dashboard for tasks, notes, and daily progress.")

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

task_tab, notes_tab, about_tab = st.tabs(["✅ Tasks", "📝 Notes", "ℹ️ About"])

with task_tab:
    st.subheader("Add a task")
    with st.form("add_task_form", clear_on_submit=True):
        title = st.text_input("Task name", placeholder="Example: Finish my Python project")
        c1, c2, c3 = st.columns(3)
        category = c1.selectbox("Category", ["Personal", "School", "Coding", "Content creation", "Other"])
        priority = c2.selectbox("Priority", ["Medium", "High", "Low"])
        due = c3.date_input("Due date", value=date.today())
        submitted = st.form_submit_button("Add task", type="primary", use_container_width=True)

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
                middle.caption(f"{category} · {priority} priority · Due {due_date}")
                if right.button("Delete", key=f"delete_task_{task_id}"):
                    delete_task(task_id)
                    st.rerun()

with notes_tab:
    st.subheader("Quick notes")
    with st.form("add_note_form", clear_on_submit=True):
        note_title = st.text_input("Note title", placeholder="Example: Video ideas")
        note_body = st.text_area("Your note", placeholder="Write something you want to remember...")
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
    - Keep data locally in `productivity.db`

    **Privacy:** This starter version does not send your tasks or notes to an external service.
    """)
    st.caption("Built with Python, Streamlit, and SQLite.")
