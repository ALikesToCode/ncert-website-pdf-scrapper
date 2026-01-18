import requests
import io
from pypdf import PdfReader

def test_extract():
    url = "https://ncert.nic.in/textbook/pdf/kehb101.pdf"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    print(f"Downloading {url}...")
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    
    print("Extracting text...")
    f = io.BytesIO(response.content)
    reader = PdfReader(f)
    page = reader.pages[0]
    text = page.extract_text()
    
    print("--- Extracted Text ---")
    print(text)
    print("----------------------")

if __name__ == "__main__":
    test_extract()
