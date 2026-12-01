# Yenzo Productivity Assistant

A beginner-friendly productivity dashboard built with Python, Streamlit, and SQLite.

## Features

- Add, complete, filter, and delete tasks
- Organize tasks by category and priority
- Set due dates
- Save and delete quick notes
- Track completion progress
- Store data locally in a SQLite database

## Requirements

- macOS, Windows, or Linux
- Python 3.9 or newer
- Internet access for the first-time package installation

## Run on your Mac

1. Download and unzip this project.
2. Open Terminal.
3. Move into the project folder. For example:

   ```bash
   cd ~/Downloads/yenzoy_productivity_assistant
   ```

4. Create a virtual environment:

   ```bash
   python3 -m venv .venv
   ```

5. Activate it:

   ```bash
   source .venv/bin/activate
   ```

6. Install the dependency:

   ```bash
   python -m pip install -r requirements.txt
   ```

7. Start the app:

   ```bash
   streamlit run app.py
   ```

Your browser should open the dashboard automatically. If it does not, open the local address shown in Terminal (usually `http://localhost:8501`).

## Your data

Tasks and notes are saved in `productivity.db` in this project folder. Keep that file if you want to preserve your data.

## GitHub

Create a new **public** repository on GitHub, then run these commands from this folder:

```bash
git init
git add app.py README.md requirements.txt
git commit -m "Create productivity assistant"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Replace the remote URL with your own repository URL. Do not upload private information or your local `productivity.db` file.
