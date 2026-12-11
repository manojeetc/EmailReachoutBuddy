# OMSCHOOL Academic Records Vault

A separate Flask module for the existing ColdEmailTracker, with a standalone HTML interface, Supabase persistence, and downloadable vector PDF reports. It does not change the tracker database or routes other than registering the new blueprint and permitting a missing original seed on a new installation.

## 1. Install over your existing folder

Back up your current project. Extract this archive into the **parent directory** of your existing `coldemailtracker` folder and merge/overwrite the source files. Keep your existing `.env`, `outreach.sqlite3`, `seed_professors.json`, and virtual environment; those files are deliberately omitted from this archive. Do not replace the original database. The archive also works as a fresh source checkout if you create a new `.env` and database; it won't contain your original outreach records.

In PowerShell, with the existing virtual environment activated:

```powershell
cd coldemailtracker
python -m pip install -r requirements.txt
```

## 2. Create the Supabase table

Open the intended Supabase project → SQL Editor → New query. Paste and execute `transcript_schema.sql`. The schema creates one dedicated JSONB record with revision-based optimistic concurrency, enables row-level security, revokes public/anon/authenticated grants, and grants only service-role select/insert/update. It does not change any other table. Ensure the `public` schema is available through the project's Data API. The JSONB model is deliberate: this is a single-family portfolio that can be saved atomically and exported as a portable backup.

## 3. Configure server environment

The uploaded base app had SQLite and Microsoft Graph settings, **not** Supabase credentials. In your existing private `.env`, append the following; keep its existing entries unchanged:

```dotenv
TRANSCRIPT_PATH=/records-vault
TRANSCRIPT_PASSWORD_HASH=PASTE_GENERATED_HASH
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_SECRET_KEY=YOUR_SERVER_ONLY_SUPABASE_SECRET_KEY
```

Use a Supabase secret key (`sb_secret_...`) or legacy service-role JWT; never use the publishable or anon key for this module. Never put the secret key in HTML, JavaScript, a public repository or browser config. The module uses the existing requests dependency against the Data API. Generate a unique strong password hash (prompt hides the password):

```powershell
python -c "from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass('Transcript password: ')))"
```

Paste the entire output into the `.env` value. Use a password different from the outreach tracker password. Optionally change `TRANSCRIPT_PATH` to a unique single path segment; it is not linked in the original app. The path is not a security boundary; authentication is enforced on every private endpoint.

## 4. Run and import the supplied Word data

```powershell
python app.py
```

Go to `http://127.0.0.1:5000/records-vault` (or your configured path). Sign in with your transcript password. Click **PDF & backup → Import JSON**, select the separately supplied `transcript_seed.private.json`, review the records, and press **Save changes**. The import does not upload until you save. Subsequent loads retrieve the saved revision from Supabase. If saving fails, inspect the error and verify the URL, key, table and Data API grants. No live database changes were made while creating this package.

## 5. Using the suite

- Overview: course, credit, requested-credit, evidence counts and a review checklist.
- Student & guardians: identity, school entry, grading policy, certification.
- Courses: add, edit, search and delete; nested course details, materials, assessments, and document URL records.
- Credit requests: maintain requested credit and approval separately from course credit; no automatic GPA or invented district credit.
- Standardized tests and awards: structured records and evidence URLs.
- Evidence library: general evidence and course-linked evidence; files themselves stay in their original external storage. No direct binary attachment upload in this release.
- PDF & backup: save, then Preview / Print PDF or Download PDF. The full version contains clickable internal destinations and external evidence links. Summary is a shorter transcript with fewer appendices. Personal contact information and birth date are excluded by default; select the privacy checkbox to include them. JSON export is a private local backup.

## 6. Security and deployment

The existing app's Flask secret signs session cookies. The transcript uses its own password and one-hour authorization flag, a password-version fingerprint, POST CSRF checks, cache-control and no-index headers, and in-process login throttling. Use HTTPS in production, set `SESSION_COOKIE_SECURE=true`, disable debug and use a production WSGI server. For Internet-facing or multi-worker deployment, configure shared rate limiting at the reverse proxy (the built-in limiter is per process), restrict access through an identity-aware proxy if possible, rotate previously exposed credentials, and ensure backups are encrypted and access-controlled. Avoid sharing exported PDFs or evidence links publicly; recipients need appropriate permissions on each external file. A hidden route alone is not security. The existing application retains its original auth design. The Supabase secret is privileged across the project; a dedicated project or least-privilege backend credential is preferable for especially sensitive production deployments.

The original Word date of birth and blank Grade 8 results were preserved, as was the inconsistent Biology Honors flag. Review notes flag these and suspicious/reused links. The Spanish course title is taken from the academic summary, not the erroneous “SCIENCE 7” in its detailed table. The certification uses the two actual guardian names rather than repeating the first guardian twice. No evidence URLs were opened or verified with the external provider.

## 7. Local verification

```powershell
python -m unittest discover -s tests -v
```

Tests exercise password gating, CSRF, mocked database persistence, concurrent revision detection, PDF response and logout. The PDF generator was exercised with the imported record and PDF link annotations checked. Live Supabase, Outlook and production hosting have not been tested.
