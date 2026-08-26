import os
import re
import webbrowser
import requests

def open_url(url):
    """Opens a website in the default web browser."""
    try:
        webbrowser.open(url)
        print(f"✅ Opened {url}")
    except Exception as e:
        print(f"❌ Error opening URL: {e}")

def search_google(query):
    """Searches a query on Google."""
    try:
        url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
        webbrowser.open(url)
        print(f"✅ Searching Google for '{query}'")
    except Exception as e:
        print(f"❌ Error searching Google: {e}")

def check_website_status(url):
    """Checks if a website is online."""
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            print(f"✅ {url} is online.")
        else:
            print(f"⚠️ {url} returned status {response.status_code}")
    except Exception as e:
        print(f"❌ Error checking website: {e}")

# ✅ Test Cases
if __name__ == "__main__":
    open_url("https://github.com")
    search_google("latest AI trends")
    check_website_status("https://www.google.com")


# ============================================================
# DOWNLOAD & READ WEBPAGE
# ============================================================

def download_file(url, folder=None, file_name=None):
    """Downloads a file from a URL (default: Downloads folder)."""
    try:
        import requests
        resp = requests.get(url, stream=True, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        name = file_name or os.path.basename(url.split("?")[0]) or "download.bin"
        dest_dir = os.path.join(os.path.expanduser("~"), "Downloads") if not folder else folder
        os.makedirs(dest_dir, exist_ok=True)
        out = os.path.join(dest_dir, name)
        base = os.path.splitext(out)
        counter = 2
        while os.path.exists(out):
            out = f"{base[0]} ({counter}){base[1]}"
            counter += 1
        size = 0
        with open(out, "wb") as f:
            for chunk in resp.iter_content(65536):
                f.write(chunk)
                size += len(chunk)
        print(f"✅ Downloaded: {out} ({size/1024:.0f} KB)")
        return f"Downloaded {size/1024:.0f} KB to: {out}"
    except Exception as e:
        return f"Error downloading: {e}"


def read_webpage(url, max_chars=2500):
    """Reads the main text content of a webpage (for summaries)."""
    try:
        import requests
        from bs4 import BeautifulSoup
        resp = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = re.sub(r"\n{3,}", "\n\n", soup.get_text("\n")).strip()
        if not text:
            return "No readable text found on that page."
        title = soup.title.string.strip() if soup.title and soup.title.string else "(untitled)"
        return f"[{title}]\n\n{text[:max_chars]}"
    except Exception as e:
        return f"Error reading webpage: {e}"
