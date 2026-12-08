"""Decision Guard's OpenAI-compatible connection, shared by the eval and live tutors."""

import asyncio
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import subprocess
import threading

from dotenv import dotenv_values
import httpx


@lru_cache
def vertex_project():
    project = os.getenv("DG_VERTEX_PROJECT")
    if project is None:
        project = dotenv_values(Path(__file__).resolve().parents[2] / ".env").get("DG_VERTEX_PROJECT")
    if project and not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project):
        raise ValueError("DG_VERTEX_PROJECT must be a Google Cloud project ID")
    return project


def api_model(model):
    if vertex_project() and model.startswith("gemini-"):
        return f"google/{model}"
    return model


class VertexAuth(httpx.Auth):
    """Reuse the signed-in gcloud user's token until shortly before its actual expiry."""

    def __init__(self):
        self.lock = threading.Lock()
        self.expiry = datetime.min.replace(tzinfo=timezone.utc)
        self.token = None

    def authorize(self, request):
        if request.url.scheme != "https" or request.url.host != "aiplatform.googleapis.com":
            raise ValueError("Vertex credentials require the Google Cloud Vertex AI endpoint")
        with self.lock:
            if self.expiry <= datetime.now(timezone.utc) + timedelta(minutes=2):
                result = subprocess.run(
                    ["gcloud", "config", "config-helper", "--min-expiry=5m",
                     "--format=json(credential.access_token,credential.token_expiry)", "--quiet"],
                    capture_output=True, text=True, timeout=40,
                )
                if result.returncode:
                    raise RuntimeError("Vertex authentication failed. Check your gcloud sign-in.")
                credential = json.loads(result.stdout)["credential"]
                self.token = credential["access_token"]
                self.expiry = datetime.fromisoformat(credential["token_expiry"].replace("Z", "+00:00"))
            request.headers["Authorization"] = f"Bearer {self.token}"
        request.headers["x-goog-user-project"] = vertex_project()

    def sync_auth_flow(self, request):
        self.authorize(request)
        yield request

    async def async_auth_flow(self, request):
        await asyncio.to_thread(self.authorize, request)
        yield request


_auth = VertexAuth()


def connection(*, langchain=False):
    project = vertex_project()
    if not project:
        return {"api_key": os.getenv("LLM_API_KEY"), "base_url": os.getenv("LLM_API_BASE_URL")}

    # The installed SDK requires a string. HTTPX replaces it with a current OAuth token.
    options = {
        "api_key": "vertex-oauth",
        "base_url": f"https://aiplatform.googleapis.com/v1/projects/{project}/locations/global/endpoints/openapi",
        "http_client": httpx.Client(auth=_auth),
    }
    if langchain:
        options["http_async_client"] = httpx.AsyncClient(auth=_auth)
    return options
