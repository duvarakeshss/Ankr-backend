"""
ECampusSession — manages an authenticated httpx session to eCampus.

Each user gets their own instance. The class handles login, CSRF extraction,
automatic re-login on session expiry, and both GET/POST requests.
"""

import time

import httpx
from bs4 import BeautifulSoup
from fastapi import HTTPException

from app.config import ECAMPUS_URL, SESSION_TIMEOUT, get_logger

logger = get_logger(__name__)


class ECampusSession:
    """Manages an authenticated httpx session to eCampus for a single user."""

    def __init__(self, rollno: str, password: str) -> None:
        self.client = httpx.Client(
            follow_redirects=True,
            timeout=30.0,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                )
            },
        )
        self.rollno = rollno
        self.password = password
        self.logged_in = False
        self.last_login: float = 0.0
        self.student_name: str = ""
        self.student_rollno: str = rollno

    def close(self) -> None:
        """Release the underlying httpx client."""
        logger.debug("Closing session for %s", self.rollno)
        self.client.close()

    @staticmethod
    def _extract_csrf(html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")
        inp = soup.find("input", {"name": "__RequestVerificationToken"})
        return inp["value"] if inp else ""

    @staticmethod
    def _is_login_page(html: str) -> bool:
        lower = html.lower()
        return 'name="rollno"' in lower or ("chkterms" in lower and "<form" in lower)

    def login(self) -> bool:
        """Authenticate with eCampus. Returns True on success."""
        logger.info("Logging into eCampus as %s …", self.rollno)

        response = self.client.get(f"{ECAMPUS_URL}/studzone/Login")
        if response.status_code != 200:
            logger.error("Failed to load login page: HTTP %d", response.status_code)
            return False

        csrf = self._extract_csrf(response.text)
        if not csrf:
            logger.error("No CSRF token found on login page")
            return False

        response = self.client.post(
            f"{ECAMPUS_URL}/studzone",
            data={
                "rollno": self.rollno,
                "password": self.password,
                "chkterms": "on",
                "__RequestVerificationToken": csrf,
            },
            follow_redirects=True,
        )

        if response.status_code == 200 and not self._is_login_page(response.text):
            self.logged_in = True
            self.last_login = time.time()
            self._resolve_student_name(response.text)
            logger.info("Login successful — %s (%s)", self.student_name, self.rollno)
            return True

        logger.error("Login failed for %s — HTTP %d", self.rollno, response.status_code)
        return False

    def ensure_logged_in(self) -> None:
        """Re-login if the session has expired or was never established."""
        if not self.logged_in or (time.time() - self.last_login > SESSION_TIMEOUT):
            logger.info("Session expired or not logged in, re-authenticating …")
            if not self.login():
                raise HTTPException(status_code=503, detail="Failed to authenticate with eCampus")

    def get(self, path: str) -> str:
        """GET a page from eCampus. Returns HTML. Re-logs in if needed."""
        self.ensure_logged_in()
        url = f"{ECAMPUS_URL}{path}"
        logger.debug("GET %s", path)
        response = self.client.get(url)

        if response.status_code == 200 and self._is_login_page(response.text):
            logger.warning("Redirected to login — session expired, re-authenticating …")
            self.logged_in = False
            self.ensure_logged_in()
            response = self.client.get(url)

        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail=f"eCampus returned {response.status_code}")
        return response.text

    def post(self, path: str, data: dict, csrf_source: str = "") -> str:
        """POST to eCampus with optional CSRF token. Returns HTML."""
        self.ensure_logged_in()

        if csrf_source:
            page = self.client.get(f"{ECAMPUS_URL}{csrf_source}")
            token = self._extract_csrf(page.text)
            if token:
                data["__RequestVerificationToken"] = token

        url = f"{ECAMPUS_URL}{path}"
        logger.debug("POST %s", path)
        response = self.client.post(url, data=data, follow_redirects=True)

        if response.status_code == 200 and self._is_login_page(response.text):
            logger.warning("Redirected to login after POST — re-authenticating …")
            self.logged_in = False
            self.ensure_logged_in()
            if csrf_source:
                page = self.client.get(f"{ECAMPUS_URL}{csrf_source}")
                token = self._extract_csrf(page.text)
                if token:
                    data["__RequestVerificationToken"] = token
            response = self.client.post(url, data=data, follow_redirects=True)

        if response.status_code != 200:
            raise HTTPException(status_code=response.status_code, detail=f"eCampus returned {response.status_code}")
        return response.text

    def _resolve_student_name(self, html: str) -> None:
        """Try to extract the student's display name from their dashboard HTML."""
        soup = BeautifulSoup(html, "html.parser")
        icon = soup.find("span", class_="profile-icon")
        if icon:
            self.student_name = icon.get_text(strip=True)
            return
        for element in soup.find_all(["span", "div", "p"]):
            text = element.get_text(strip=True)
            if text and "welcome" in text.lower() and len(text) < 60:
                self.student_name = text.replace("Welcome,", "").replace("Welcome", "").strip()
                return
        self.student_name = self.rollno.upper()