# Barometers

Barometers is a FastAPI-based outlet counting platform with JWT authentication, outlet-scoped inventory, voice transcription, and text-to-speech confirmations.

## Database Configuration

1. Create a free MongoDB Atlas account and provision an **M0** cluster.
2. Create a database user with a strong password.
3. Open **Network Access** and add the temporary allowlist entry `0.0.0.0/0` so the app can connect from your hosting platform during setup.
4. Open the cluster, click **Connect**, and choose **Drivers**.
5. Copy the connection string and replace the placeholders:

```text
mongodb+srv://<username>:<password>@<cluster-host>/<database>?retryWrites=true&w=majority
```

6. Put that string into `MONGODB_URI` in your `.env` file.

## Environment Variables

Create a project-root `.env` file with the following keys:

```env
MONGODB_URI=mongodb+srv://<username>:<password>@<cluster-host>/<database>?retryWrites=true&w=majority
JWT_SECRET=replace-with-a-long-random-secret
GROQ_API_KEY=replace-with-your-groq-api-key
PORT=10000
```

Notes:

- `MONGODB_URI` powers all MongoDB access.
- `JWT_SECRET` signs and verifies login tokens.
- `GROQ_API_KEY` is required for speech-to-text.
- `PORT` is used by Render, Railway, and local deployment commands.

## Local Run

```bash
py -m uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

If your shell does not expand `$PORT`, set it first or replace it with a numeric value.

## Deployment on Render

1. Push the repository to GitHub.
2. Create a new **Web Service** in Render and connect the repository.
3. Set the environment to Python.
4. Add the environment variables from the previous section in Render's dashboard.
5. Set the start command exactly to:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

6. Deploy the service.

## Deployment on Railway

1. Push the repository to GitHub.
2. Create a new Railway project from the repository.
3. Add the required environment variables in Railway's Variables panel.
4. Ensure Railway uses Python and installs dependencies from `requirements.txt`.
5. Set the start command exactly to:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

6. Deploy and verify the app is reachable.

## Security Notes

- Keep `.env` out of version control.
- Rotate `JWT_SECRET` when you suspect token compromise.
- Replace the temporary `0.0.0.0/0` MongoDB allowlist with provider-specific IP ranges after initial validation.
- The voice endpoints are rate-limited in-memory per IP and return generic client messages on internal failures.

## Scoping Audit

Run the outlet-scoping helper before releasing backend changes:

```bash
py check_scoping.py
```

The script checks `app/routers/auth.py`, `app/routers/inventory.py`, `app/routers/counts.py`, and `app/routers/voice.py` for outlet-scoping coverage.
