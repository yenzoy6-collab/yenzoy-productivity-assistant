# Streamlit Troubleshooting Skill

## Purpose
Help a beginner diagnose and fix errors in the Yenzo Productivity Assistant.

## Workflow
1. Read the complete error message and traceback.
2. Identify the exact file, line, function, parameter, and rejected value.
3. Check the installed Streamlit version and use only parameters supported by it.
4. Explain the cause in plain language.
5. Propose the smallest code change that fixes the issue.
6. Preserve all existing features and the `productivity.db` database.
7. Never claim a fix was tested unless it was actually run.

## Known API detail
`st.date_input(format=...)` supports numeric date patterns, including:
- `YYYY/MM/DD`
- `DD/MM/YYYY`
- `MM/DD/YYYY`
- `YYYY.MM.DD`
- `DD.MM.YYYY`
- `MM.DD.YYYY`
- `YYYY-MM-DD`
- `DD-MM-YYYY`
- `MM-DD-YYYY`

Month-name patterns such as `MMM DD, YYYY` are not accepted by the installed
Streamlit version in this project. For a Sri Lankan-style year/month/day display,
use `YYYY/MM/DD`.

## Safety
Do not delete, recreate, or overwrite `productivity.db`. Make a backup of source
code before large changes. Keep fixes minimal and explain any manual steps.
