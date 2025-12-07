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
