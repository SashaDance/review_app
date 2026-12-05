# LEPT Review

A shared review library for the Philippine secondary-level Licensure Examination for Professional Teachers. Study with flashcards or four-choice practice questions and track your own recall, accuracy, and coverage.

## Run locally

Use Python 3.12 or later. From the project directory:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

On Windows, run the equivalent commands in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Open [the local app](http://127.0.0.1:8000/) and sign in with the organizer account. In your account menu, choose **Manage members** to create each classmate’s account. Leave staff and superuser permissions unchecked for members. Members can change their passwords from their account menu.

The SQLite database is stored in `review.sqlite3`. Accounts, material, and results persist across restarts. The library starts empty and the topic catalog is seeded by the migrations.

To keep existing accounts, study material, and results when moving to another computer, stop the app and copy `review.sqlite3` separately to the new project directory before running migrations. If you reuse that database, sign in with your existing account. Git is used for the source code, and the database file is excluded.

### Open on a phone on the same Wi-Fi

Find the host computer’s Wi-Fi IP address. For example, on macOS, check **System Settings → Wi-Fi → Details → TCP/IP**. Replace `192.168.1.23` below with that address:

```sh
LEPT_ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.23 .venv/bin/python manage.py runserver 0.0.0.0:8000
```

On the phone or another computer on the same network, open `http://192.168.1.23:8000/`. This is a local development server. Online deployment is outside this version.

## Add or import study material

Open **Flashcards** or **Practice Questions**, then select a folder. Use **Add flashcard** or **Add question** for a single item. For a batch, choose **Import Excel** and download the template from the destination folder.

- Use the **Items** sheet, one item per row, and keep the headers supplied in the template. Copy the topic code from **Topic codes**.
- A flashcard needs a front and back. A question needs four distinct choices and a correct-option letter from A to D. A rationale is optional.
- Upload a workbook and review the preview. Fix any reported errors in Excel and upload again. The confirmation adds the valid new items. Blank rows and exact duplicates are skipped. Each upload supports up to 1,000 rows and 2 MB.
- Everyone can study and contribute. Authors can edit or archive their own material. The organizer can edit or archive any item.

## Sessions and progress

Choose how many items to study from the selected folder or topic. Questions show the score and answers after submission. Flashcards reveal the backs at the end so you can mark each one **Recalled** or **Study again**.

**My progress** includes folder and topic summaries and links to completed sessions. Coverage counts current items you have answered or rated. Recall and accuracy use your latest results for those items. Changing an item’s content can reset its coverage for the revised version, while the original result remains in your history.

## Exam blueprint

PRC schedules the exam for March 21, 2027. The local catalog includes 99 topics. General Education and all five requested specializations use the amended 2025 annex. That annex’s Professional Education section is headed Elementary, so the app labels the 2022 Secondary Professional Education tags provisional. Topic records carry the edition, source link, and PDF page.

- [PRC 2027 exam schedule](https://www.prc.gov.ph/2027-schedule-examination)
- [PRC Board for Professional Teachers](https://prc.gov.ph/Pages/PRBv4/ProfessionalTeachersv10.htm)
- [Amended 2025 annex](https://prc.gov.ph/sites/default/files/2025-11%20published%20tos%20BOPT.pdf)
- [2022 annex, Secondary Professional Education](https://prc.gov.ph/sites/default/files/2022%20-11%20Annex%20A%20PTeacher.pdf#page=9)

## Run checks

```sh
.venv/bin/python manage.py check
.venv/bin/python manage.py test
```
