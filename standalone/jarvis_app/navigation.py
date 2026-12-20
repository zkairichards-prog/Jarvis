"""Explicit navigation to web URLs through the system browser."""
from urllib.parse import urlsplit
import webbrowser

def open_url(url, opener=webbrowser.open_new_tab):
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username or u.password or len(url)>2048:
        raise ValueError("Enter an HTTPS URL without credentials.")
    if not opener(url): raise RuntimeError("The default browser could not be opened.")
