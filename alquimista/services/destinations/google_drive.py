from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import time
import urllib.parse
import webbrowser
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import requests

from ...errors import AlquimistaError, AuthenticationError
from ...markdown import sha256_text
from ...models import now_iso
from ...runtime import CancellationToken, LogCallback, ProgressCallback
from ...session_store import delete_session_file, load_session, save_session, session_exists
from ...storage import PACKAGE_INDEX_NAME, atomic_write_text, confined_path

DRIVE_SYNC_STATE_NAME = "drive_sync_state.json"
DRIVE_OAUTH_SESSION_ID = "google_drive_oauth"
GOOGLE_DOC_MIME = "application/vnd.google-apps.document"
GOOGLE_DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.file"
GOOGLE_AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
GOOGLE_DRIVE_UPLOAD_API = "https://www.googleapis.com/upload/drive/v3/files"

_FOLDER_URL_RE = re.compile(r"/folders/([A-Za-z0-9_-]+)")


def extract_drive_folder_id(folder_input: str) -> str:
    """Extract a Google Drive folder ID from either a raw ID or a Drive folder URL."""
    raw = folder_input.strip()
    if not raw:
        return ""
    match = _FOLDER_URL_RE.search(raw)
    if match:
        return match.group(1)
    if "://" in raw:
        parsed = urllib.parse.urlparse(raw)
        query_id = urllib.parse.parse_qs(parsed.query).get("id", [""])[0].strip()
        if query_id:
            return query_id
        raise AlquimistaError(
            "URL de pasta do Google Drive inválida. Cole o link da pasta ou apenas o ID."
        )
    return raw


@dataclass(slots=True)
class GoogleOAuthClientConfig:
    client_id: str
    client_secret: str
    auth_uri: str = GOOGLE_AUTH_URI
    token_uri: str = GOOGLE_TOKEN_URI


def load_oauth_client_config(credentials_path: Path) -> GoogleOAuthClientConfig:
    """Load Desktop OAuth client credentials exported from Google Cloud Console."""
    if not credentials_path.is_file():
        raise AuthenticationError(f"Arquivo de credenciais não encontrado: {credentials_path}")
    try:
        payload = json.loads(credentials_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AuthenticationError(f"Não foi possível ler o arquivo de credenciais: {exc}") from exc

    block = payload.get("installed") or payload.get("web") or payload
    client_id = str(block.get("client_id") or "").strip()
    client_secret = str(block.get("client_secret") or "").strip()
    if not client_id or not client_secret:
        raise AuthenticationError(
            "O JSON selecionado não contém 'client_id' e 'client_secret' válidos de OAuth Desktop."
        )
    return GoogleOAuthClientConfig(
        client_id=client_id,
        client_secret=client_secret,
        auth_uri=str(block.get("auth_uri") or GOOGLE_AUTH_URI),
        token_uri=str(block.get("token_uri") or GOOGLE_TOKEN_URI),
    )


class GoogleDriveOAuthManager:
    """Desktop OAuth2 (PKCE + loopback) manager storing tokens via DPAPI session_store."""

    def __init__(
        self,
        *,
        session_id: str = DRIVE_OAUTH_SESSION_ID,
        http_session: requests.Session | None = None,
    ) -> None:
        self.session_id = session_id
        self.http_session = http_session or requests.Session()

    def is_connected(self) -> bool:
        return session_exists(self.session_id)

    def disconnect(self) -> None:
        delete_session_file(self.session_id)

    def authorize_interactive(
        self,
        client_config: GoogleOAuthClientConfig,
        *,
        timeout_seconds: int = 180,
    ) -> dict[str, Any]:
        """Run loopback OAuth2 flow in the user's browser and persist tokens securely."""
        code_verifier = secrets.token_urlsafe(64)
        digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
        code_challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        expected_state = secrets.token_urlsafe(24)

        received: dict[str, str] = {}

        class _CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                if "error" in params:
                    received["error"] = params["error"][0]
                if "code" in params:
                    received["code"] = params["code"][0]
                if "state" in params:
                    received["state"] = params["state"][0]
                body = (
                    "<html><body style='font-family:Segoe UI,sans-serif;padding:32px;'>"
                    "<h2>ALQuimista Studio</h2>"
                    "<p>Autenticação concluída. Você pode fechar esta aba e voltar ao aplicativo.</p>"
                    "</body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

        server = HTTPServer(("127.0.0.1", 0), _CallbackHandler)
        server.timeout = float(timeout_seconds)
        port = server.server_address[1]
        redirect_uri = f"http://127.0.0.1:{port}/callback"

        auth_params = urllib.parse.urlencode(
            {
                "client_id": client_config.client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": GOOGLE_DRIVE_SCOPE,
                "access_type": "offline",
                "prompt": "consent",
                "state": expected_state,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            }
        )
        auth_url = f"{client_config.auth_uri}?{auth_params}"
        webbrowser.open(auth_url)

        try:
            server.handle_request()
        finally:
            server.server_close()

        if "error" in received:
            raise AuthenticationError(f"Autorização Google recusada: {received['error']}")
        if received.get("state") != expected_state or not received.get("code"):
            raise AuthenticationError(
                "Não foi possível concluir o login no Google Drive (tempo esgotado ou estado inválido)."
            )

        response = self.http_session.post(
            client_config.token_uri,
            data={
                "code": received["code"],
                "client_id": client_config.client_id,
                "client_secret": client_config.client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
                "code_verifier": code_verifier,
            },
            timeout=30,
        )
        if response.status_code >= 400:
            raise AuthenticationError(
                f"Falha ao obter token do Google Drive (HTTP {response.status_code}): {response.text[:300]}"
            )
        token_data = response.json()
        expires_in = int(token_data.get("expires_in", 3600))
        stored = {
            "access_token": str(token_data.get("access_token") or ""),
            "refresh_token": str(token_data.get("refresh_token") or ""),
            "expires_at": time.time() + max(60, expires_in - 60),
            "client_id": client_config.client_id,
            "client_secret": client_config.client_secret,
            "token_uri": client_config.token_uri,
            "connected_at": now_iso(),
        }
        save_session(self.session_id, stored)
        return stored

    def get_valid_access_token(self) -> str:
        """Return a valid access token, refreshing automatically when expired."""
        state = load_session(self.session_id)
        access_token = str(state.get("access_token") or "")
        expires_at = float(state.get("expires_at") or 0)
        if access_token and time.time() < expires_at:
            return access_token

        refresh_token = str(state.get("refresh_token") or "")
        client_id = str(state.get("client_id") or "")
        client_secret = str(state.get("client_secret") or "")
        token_uri = str(state.get("token_uri") or GOOGLE_TOKEN_URI)
        if not refresh_token or not client_id or not client_secret:
            raise AuthenticationError(
                "Sessão do Google Drive expirada. Conecte sua conta Google novamente."
            )

        response = self.http_session.post(
            token_uri,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=30,
        )
        if response.status_code >= 400:
            raise AuthenticationError(
                f"Falha ao renovar sessão do Google Drive (HTTP {response.status_code}). Reconecte sua conta."
            )
        refreshed = response.json()
        new_access = str(refreshed.get("access_token") or "")
        if not new_access:
            raise AuthenticationError("Resposta de renovação do Google Drive sem access_token.")
        state["access_token"] = new_access
        state["expires_at"] = time.time() + max(60, int(refreshed.get("expires_in", 3600)) - 60)
        save_session(self.session_id, state)
        return new_access


@dataclass(slots=True)
class DrivePublishPlanItem:
    filename: str
    doc_name: str
    content_hash: str
    action: str  # "create" | "update" | "unchanged"
    existing_file_id: str = ""
    pages: int = 0
    characters: int = 0


@dataclass(slots=True)
class DriveFileResult:
    filename: str
    doc_name: str
    status: str  # "created" | "updated" | "unchanged" | "failed"
    file_id: str = ""
    web_view_link: str = ""
    error: str = ""


@dataclass(slots=True)
class DrivePublishReport:
    folder_id: str
    convert_to_google_doc: bool
    duration_seconds: float
    created: int
    updated: int
    unchanged: int
    failed: int
    files: list[DriveFileResult] = field(default_factory=list)
    generated_at: str = field(default_factory=now_iso)


def _build_multipart_related(
    metadata: dict[str, Any],
    content_bytes: bytes,
    content_mime: str,
) -> tuple[bytes, str]:
    boundary = f"alquimista_{secrets.token_hex(12)}"
    meta_json = json.dumps(metadata, ensure_ascii=False).encode("utf-8")
    parts = [
        f"--{boundary}\r\n".encode("ascii"),
        b"Content-Type: application/json; charset=UTF-8\r\n\r\n",
        meta_json,
        f"\r\n--{boundary}\r\n".encode("ascii"),
        f"Content-Type: {content_mime}\r\n\r\n".encode("ascii"),
        content_bytes,
        f"\r\n--{boundary}--\r\n".encode("ascii"),
    ]
    return b"".join(parts), f"multipart/related; boundary={boundary}"


class GoogleDrivePublishService:
    """Publishes consolidated packages to Google Drive as in-place updated Google Docs."""

    def __init__(
        self,
        *,
        http_session: requests.Session | None = None,
        token: CancellationToken | None = None,
        log: LogCallback | None = None,
        progress: ProgressCallback | None = None,
    ) -> None:
        self.http_session = http_session or requests.Session()
        self.token = token or CancellationToken()
        self.log = log or (lambda _msg: None)
        self.progress = progress or (lambda _done, _total, _item: None)

    @staticmethod
    def _load_drive_state(packages_dir: Path) -> dict[str, Any]:
        state_path = packages_dir / DRIVE_SYNC_STATE_NAME
        if not state_path.is_file():
            return {"files": {}, "folder_id": ""}
        try:
            data = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("files", {})
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"files": {}, "folder_id": ""}

    @staticmethod
    def _load_package_records(packages_dir: Path) -> list[dict[str, Any]]:
        index_path = packages_dir / PACKAGE_INDEX_NAME
        if index_path.is_file():
            try:
                data = json.loads(index_path.read_text(encoding="utf-8"))
                packages = data.get("packages", [])
                if isinstance(packages, list) and packages:
                    return packages
            except (OSError, json.JSONDecodeError):
                pass
        records: list[dict[str, Any]] = []
        if packages_dir.is_dir():
            for md_file in sorted(packages_dir.glob("*.md")):
                text = md_file.read_text(encoding="utf-8")
                records.append(
                    {
                        "filename": md_file.name,
                        "pages": 0,
                        "characters": len(text),
                        "content_hash": sha256_text(text),
                    }
                )
        return records

    def plan_publish(self, packages_dir: Path) -> list[DrivePublishPlanItem]:
        """Compare local consolidated packages with drive_sync_state.json without network calls."""
        packages_dir = packages_dir.resolve()
        records = self._load_package_records(packages_dir)
        state = self._load_drive_state(packages_dir)
        known_files: dict[str, Any] = state.get("files", {})
        plan: list[DrivePublishPlanItem] = []

        for rec in records:
            filename = str(rec.get("filename") or "")
            if not filename:
                continue
            file_path = confined_path(packages_dir, filename)
            if not file_path.is_file():
                continue
            content_hash = str(rec.get("content_hash") or "")
            if not content_hash:
                content_hash = sha256_text(file_path.read_text(encoding="utf-8"))
            prev = known_files.get(filename) or {}
            existing_id = str(prev.get("file_id") or "")
            prev_hash = str(prev.get("content_hash") or "")
            if existing_id and prev_hash == content_hash:
                action = "unchanged"
            elif existing_id:
                action = "update"
            else:
                action = "create"
            plan.append(
                DrivePublishPlanItem(
                    filename=filename,
                    doc_name=Path(filename).stem,
                    content_hash=content_hash,
                    action=action,
                    existing_file_id=existing_id,
                    pages=int(rec.get("pages") or 0),
                    characters=int(rec.get("characters") or 0),
                )
            )
        return plan

    def publish_packages(
        self,
        packages_dir: Path,
        access_token: str,
        *,
        folder_id: str = "",
        convert_to_google_doc: bool = True,
        force_update: bool = False,
    ) -> DrivePublishReport:
        """Upload new packages and update modified ones in-place (preserving Drive file_id)."""
        started = time.monotonic()
        packages_dir = packages_dir.resolve()
        clean_folder_id = extract_drive_folder_id(folder_id) if folder_id else ""
        plan = self.plan_publish(packages_dir)
        if not plan:
            raise AlquimistaError(
                f"Nenhum pacote consolidado (.md) encontrado em {packages_dir}."
            )

        state = self._load_drive_state(packages_dir)
        known_files: dict[str, Any] = dict(state.get("files", {}))
        results: list[DriveFileResult] = []
        created = updated = unchanged = failed = 0

        for idx, item in enumerate(plan, start=1):
            self.token.check()
            self.progress(idx, len(plan), item.filename)
            if item.action == "unchanged" and not force_update:
                prev = known_files.get(item.filename) or {}
                unchanged += 1
                results.append(
                    DriveFileResult(
                        filename=item.filename,
                        doc_name=item.doc_name,
                        status="unchanged",
                        file_id=item.existing_file_id,
                        web_view_link=str(prev.get("web_view_link") or ""),
                    )
                )
                self.log(f"[Google Drive] Inalterado (ignorado): {item.filename}")
                continue

            file_path = confined_path(packages_dir, item.filename)
            content_bytes = file_path.read_bytes()
            target_name = item.doc_name if convert_to_google_doc else item.filename
            metadata: dict[str, Any] = {"name": target_name}
            if convert_to_google_doc:
                metadata["mimeType"] = GOOGLE_DOC_MIME

            try:
                file_id = item.existing_file_id
                if file_id:
                    resp = self._upload_request(
                        "PATCH",
                        f"{GOOGLE_DRIVE_UPLOAD_API}/{file_id}?uploadType=multipart&fields=id,name,webViewLink",
                        access_token=access_token,
                        metadata=metadata,
                        content_bytes=content_bytes,
                    )
                    if resp.status_code == 404:
                        # File was deleted remotely in Drive; recreate it cleanly.
                        file_id = ""
                    elif resp.status_code >= 400:
                        raise AlquimistaError(
                            f"HTTP {resp.status_code}: {resp.text[:300]}"
                        )
                    else:
                        data = resp.json()
                        updated += 1
                        link = str(data.get("webViewLink") or "")
                        known_files[item.filename] = {
                            "file_id": str(data.get("id") or file_id),
                            "doc_name": target_name,
                            "content_hash": item.content_hash,
                            "web_view_link": link,
                            "synced_at": now_iso(),
                        }
                        results.append(
                            DriveFileResult(
                                filename=item.filename,
                                doc_name=target_name,
                                status="updated",
                                file_id=str(data.get("id") or file_id),
                                web_view_link=link,
                            )
                        )
                        self.log(f"[Google Drive] Atualizado no lugar: {target_name}")
                        continue

                if clean_folder_id:
                    metadata["parents"] = [clean_folder_id]
                resp = self._upload_request(
                    "POST",
                    f"{GOOGLE_DRIVE_UPLOAD_API}?uploadType=multipart&fields=id,name,webViewLink",
                    access_token=access_token,
                    metadata=metadata,
                    content_bytes=content_bytes,
                )
                if resp.status_code >= 400:
                    raise AlquimistaError(f"HTTP {resp.status_code}: {resp.text[:300]}")
                data = resp.json()
                new_id = str(data.get("id") or "")
                link = str(data.get("webViewLink") or "")
                created += 1
                known_files[item.filename] = {
                    "file_id": new_id,
                    "doc_name": target_name,
                    "content_hash": item.content_hash,
                    "web_view_link": link,
                    "synced_at": now_iso(),
                }
                results.append(
                    DriveFileResult(
                        filename=item.filename,
                        doc_name=target_name,
                        status="created",
                        file_id=new_id,
                        web_view_link=link,
                    )
                )
                self.log(f"[Google Drive] Criado Google Doc: {target_name}")
            except Exception as exc:
                failed += 1
                results.append(
                    DriveFileResult(
                        filename=item.filename,
                        doc_name=target_name,
                        status="failed",
                        file_id=item.existing_file_id,
                        error=str(exc),
                    )
                )
                self.log(f"[Google Drive] Falha em {item.filename}: {exc}")

        state_payload = {
            "folder_id": clean_folder_id or state.get("folder_id", ""),
            "convert_to_google_doc": convert_to_google_doc,
            "updated_at": now_iso(),
            "files": known_files,
        }
        atomic_write_text(
            packages_dir / DRIVE_SYNC_STATE_NAME,
            json.dumps(state_payload, ensure_ascii=False, indent=2),
        )

        return DrivePublishReport(
            folder_id=clean_folder_id,
            convert_to_google_doc=convert_to_google_doc,
            duration_seconds=round(time.monotonic() - started, 2),
            created=created,
            updated=updated,
            unchanged=unchanged,
            failed=failed,
            files=results,
        )

    def _upload_request(
        self,
        method: str,
        url: str,
        *,
        access_token: str,
        metadata: dict[str, Any],
        content_bytes: bytes,
    ) -> requests.Response:
        body, content_type = _build_multipart_related(
            metadata, content_bytes, "text/markdown; charset=UTF-8"
        )
        return self.http_session.request(
            method,
            url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": content_type,
            },
            data=body,
            timeout=120,
        )
