# Classroom Automation System

This is a university lab project by **The Code Duo**.

The portal is for **Indus University, BS(SE)-25B, Fall 2026**. It shows when a class is running, the weekly timetable, and tickets when a class is off or a room needs maintenance.

You do not need a separate database server. The first time you run the app, it creates a local file named `classroom.db`.

## What the portal does

- Shows today's classes as upcoming, in session, delayed, class off, or completed
- Shows the Fall 2026 timetable for BS(SE)-25B
- Lets a student report that a class was not held
- Lets faculty mark a class in session, delayed, or off
- Creates a class-off ticket automatically when faculty marks a class off
- Lets students and faculty report maintenance problems such as a projector, AC, lights, furniture, or network
- Lets maintenance staff and the academic office update ticket status

Tuesday, Saturday, and Sunday have no class for this section.

## Before you start

Install **Python 3.10 or newer**.

Check it with:

```bash
python3 --version
```

On Windows, use:

```bash
python --version
```

If Python is missing, install it from [python.org](https://www.python.org/downloads/) and tick **Add Python to PATH** during setup.

## Setup and run on a lab PC

Open a terminal in this project folder, then follow the steps for your computer.

### Linux or macOS

1. Create a private Python environment:

```bash
python3 -m venv .venv
```

2. Turn that environment on:

```bash
source .venv/bin/activate
```

3. Install the packages this project needs:

```bash
pip install -r requirements.txt
```

4. Start the portal with debugging on:

```bash
python app.py --debug
```

### Windows

1. Create a private Python environment:

```bash
python -m venv .venv
```

2. Turn that environment on:

```bash
.venv\Scripts\activate
```

3. Install the packages:

```bash
pip install -r requirements.txt
```

4. Start the portal with debugging on:

```bash
python app.py --debug
```

### If the lab PC will not create a virtual environment

You can still run it like this:

```bash
pip install -r requirements.txt
python app.py --debug
```

## Open the portal

When the terminal says the server is running, open this address in the browser:

[http://127.0.0.1:48721](http://127.0.0.1:48721)

Leave the terminal open while you use the portal. To stop the server, click the terminal and press `Ctrl + C`.

`--debug` is for the lab demo. If you change the code, the server reloads. If a page crashes, Flask shows the error in the browser.

## Which account to use

The lab demo has no password. Choose the account that matches the screen you want to show.

| Account | Role | What to show |
| --- | --- | --- |
| Warisha Zehra | Student | Timetable, today's classes, and new tickets |
| Muhammad Shahab Siddiqui | Faculty | Mark Software Engineering in session, delayed, or off |
| Ameer Mehmood | Faculty | Data Structures theory |
| Bisma Hameed | Faculty | Data Structures lab |
| Sarfraz Hussain | Faculty | Digital Logic Design |
| Adil Noor Soomro | Faculty | Calculus and Analytical Geometry |
| Farha Sadia Qureshi | Faculty | Communication and Presentation Skills |
| Muhammad Younis | Faculty | Pakistan Studies |
| Maintenance Office | Maintenance | Update maintenance tickets |
| Campus Desk | Admin | See every class and every ticket |

Use **Switch account** at the top to move from one role to another.

## A simple demo flow

1. Enter as **Warisha Zehra**.
2. Open **Timetable** and show the weekly class timings.
3. Open **Live classes**. On a teaching day, show whether each class is upcoming, running, or finished.
4. Click **Generate ticket** and report a class that was not held, or a room problem.
5. Switch to the faculty member for that class and mark the class off. A ticket is created automatically.
6. Switch to **Maintenance Office** and mark a maintenance ticket as in progress or resolved.

## Reset the sample data

The first run fills `classroom.db` with the BS(SE)-25B student, teachers, rooms, timetable, and sample tickets.

To start again with fresh sample data:

1. Stop the server with `Ctrl + C`.
2. Delete `classroom.db`.
3. Start the server again with `python app.py --debug`.

## Show the portal on another lab computer

If another PC on the same lab network needs to open the portal, start it without debug mode:

```bash
python app.py --host 0.0.0.0 --port 48721
```

Then open `http://LAB-PC-IP:48721` on the other computer. Replace `LAB-PC-IP` with the lab PC's local IP address.

## Debug during the lab

1. Keep `python app.py --debug` running so reload messages stay visible.
2. In VS Code or PyCharm, put a breakpoint in `schedule.py` on `resolve_status`, or in `app.py` on `mark_class` or `new_ticket`.
3. If a page fails, read the Flask debugger page in the browser. It shows the Python error while debug mode is on.

## Run on Google Colab

Use this when the lab PC cannot install packages or run Python locally.

1. Upload this project folder to Google Colab, or clone the repository there.
2. Open `colab_classroom_automation.ipynb`.
3. Run every cell from top to bottom.
4. Open the link printed by the last cell. That link works for the same Colab session.

Colab only runs the project. The portal itself is this Python Flask app.

## Project files

- `app.py` starts the portal and handles the pages
- `db.py` creates the local database and sample campus data
- `schedule.py` decides whether a class is upcoming, running, or finished
- `templates/` holds the page layouts
- `static/` holds the page styling
- `requirements.txt` lists the Python packages
- `colab_classroom_automation.ipynb` runs the same portal on Google Colab
- `tests/` checks the main ticket and class-status flows

## Run the tests

After the packages in `requirements.txt` are installed:

```bash
python -m pytest -q
```
