import os
import requests
import time
from playwright.sync_api import sync_playwright

BASE_URL = "https://ncert.nic.in/textbook.php?ln=en"
DOWNLOAD_DIR = "downloads"

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

def download_file(url, filepath):
    if os.path.exists(filepath):
        print(f"Skipping already downloaded: {filepath}")
        return

    print(f"Downloading {url} to {filepath}...")
    try:
        response = requests.get(url, stream=True)
        response.raise_for_status()
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"Successfully downloaded: {filepath}")
    except Exception as e:
        print(f"Failed to download {url}: {e}")

def main():
    ensure_dir(DOWNLOAD_DIR)
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        print("Navigating to NCERT website...")
        page.goto(BASE_URL)
        
        # Get all classes
        # The select name is 'tclass'
        # Options are usually 1-12
        class_options = page.eval_on_selector_all('select[name="tclass"] option', """
            options => options.map(o => ({text: o.text, value: o.value}))
                              .filter(o => o.value !== '' && o.value !== '0' && !o.text.includes('Select'))
        """)
        
        print(f"Found {len(class_options)} classes.")

        for class_opt in class_options:
            class_name = class_opt['text']
            class_val = class_opt['value']
            print(f"\nProcessing {class_name}...")
            
            # Select class
            page.select_option('select[name="tclass"]', class_val)
            
            # Wait for subject select to be populated (it might happen via AJAX)
            time.sleep(1) # simple wait for ajax
            
            subject_options = page.eval_on_selector_all('select[name="tsubject"] option', """
                options => options.map(o => ({text: o.text, value: o.value}))
                                  .filter(o => o.value !== '' && o.value !== '0' && o.value !== '-1' && !o.text.includes('Select'))
            """)
            
            if not subject_options:
                print(f"No subjects found for {class_name}")
                continue

            for subj_opt in subject_options:
                subj_name = subj_opt['text']
                subj_val = subj_opt['value']
                print(f"  Processing Subject: {subj_name}...")
                
                # Select subject
                page.select_option('select[name="tsubject"]', subj_val)
                time.sleep(1) # wait for book select
                
                book_options = page.eval_on_selector_all('select[name="tbook"] option', """
                    options => options.map(o => ({text: o.text, value: o.value}))
                                      .filter(o => o.value !== '' && o.value !== '0' && o.value !== '-1' && !o.text.includes('Select'))
                """)
                
                if not book_options:
                    print(f"  No books found for {class_name} - {subj_name}")
                    continue
                    
                for book_opt in book_options:
                    book_title = book_opt['text']
                    book_val = book_opt['value']
                    
                    # book_val format: "textbook.php?kehb1=0-14"
                    # We need 'kehb1'
                    try:
                        # Extract parameter part: ?kehb1=0-14
                        params_part = book_val.split('?')[1]
                        # Extract key: kehb1
                        book_code = params_part.split('=')[0]
                    except IndexError:
                        print(f"    Skipping malformed book value: {book_val}")
                        continue
                        
                    print(f"    Found Book: {book_title} (Code: {book_code})")
                    
                    # Construct Download URL
                    zip_url = f"https://ncert.nic.in/textbook/pdf/{book_code}dd.zip"
                    
                    # Create directory structure
                    # Clean names to be filesystem safe
                    safe_class = "".join([c for c in class_name if c.isalnum() or c in (' ', '_')]).strip()
                    safe_subj = "".join([c for c in subj_name if c.isalnum() or c in (' ', '_')]).strip()
                    safe_book = "".join([c for c in book_title if c.isalnum() or c in (' ', '_')]).strip()
                    
                    book_dir = os.path.join(DOWNLOAD_DIR, safe_class, safe_subj)
                    ensure_dir(book_dir)
                    
                    filename = f"{safe_book}.zip"
                    filepath = os.path.join(book_dir, filename)
                    
                    download_file(zip_url, filepath)

        browser.close()

if __name__ == "__main__":
    main()
