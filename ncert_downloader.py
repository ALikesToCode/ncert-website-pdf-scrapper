import os
import requests
import time
import zipfile
import re
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

BASE_URL = "https://ncert.nic.in/textbook.php?ln=en"
DOWNLOAD_DIR = "downloads"

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

def sanitize_filename(name):
    return re.sub(r'[<>:"/\\|?*]', '', name).strip()

def extract_title_from_pdf(pdf_path):
    try:
        reader = PdfReader(pdf_path)
        if not reader.pages:
            return None
        page = reader.pages[0]
        text = page.extract_text()
        
        # Simple heuristic to find a title
        # 1. Split into lines
        lines = text.split('\n')
        
        # 2. Filter invalid/noise lines
        valid_lines = []
        for line in lines:
            normalized = line.strip().lower()
            if not normalized: 
                continue
            if "rationalised" in normalized: continue
            if "reprint" in normalized: continue
            if "not to be republished" in normalized: continue
            if "copyright" in normalized: continue
            # Add more filters as discovered
            
            valid_lines.append(line.strip())
            
        if not valid_lines:
            return None
            
        # 3. Pick the most likely title
        # Often the first line, or the line after "Chapter X"
        for i, line in enumerate(valid_lines):
            if "chapter" in line.lower() and len(line) < 20: 
                # Likely "Chapter 1" label, title is next
                if i + 1 < len(valid_lines):
                    return valid_lines[i+1]
        
        # Fallback: First valid line
        return valid_lines[0]
        
    except Exception as e:
        print(f"Error reading PDF {pdf_path}: {e}")
        return None

def process_zip_file(zip_path, extract_to):
    print(f"Extracting {zip_path} to {extract_to}...")
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_to)
            
        # Process extracted PDFs
        for root, dirs, files in os.walk(extract_to):
            for file in files:
                if file.lower().endswith('.pdf'):
                    pdf_path = os.path.join(root, file)
                    title = extract_title_from_pdf(pdf_path)
                    
                    if title:
                        safe_title = sanitize_filename(title)
                        # Avoid super long filenames
                        if len(safe_title) > 50:
                            safe_title = safe_title[:50]
                            
                        new_name = f"{os.path.splitext(file)[0]} - {safe_title}.pdf"
                        new_path = os.path.join(root, new_name)
                        
                        try:
                            os.rename(pdf_path, new_path)
                            print(f"Renamed: {file} -> {new_name}")
                        except OSError as e:
                            print(f"Could not rename {file}: {e}")
                    else:
                        print(f"Could not extract title for {file}")
                        
        # Optionally delete zip after extraction
        # os.remove(zip_path) 
        
    except zipfile.BadZipFile:
        print(f"Error: {zip_path} is not a valid zip file")

def download_file(url, filepath):
    if os.path.exists(filepath):
        print(f"Skipping already downloaded: {filepath}")
        return True # Existed

    print(f"Downloading {url} to {filepath}...")
    try:
        response = requests.get(url, stream=True)
        response.raise_for_status()
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"Successfully downloaded: {filepath}")
        return True # Downloaded
    except Exception as e:
        print(f"Failed to download {url}: {e}")
        return False

def main():
    ensure_dir(DOWNLOAD_DIR)
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        print("Navigating to NCERT website...")
        page.set_default_timeout(60000)
        page.goto(BASE_URL)
        
        # Get all classes
        class_options = page.eval_on_selector_all('select[name="tclass"] option', """
            options => options.map(o => ({text: o.text, value: o.value}))
                              .filter(o => o.value !== '' && o.value !== '0' && !o.text.includes('Select'))
        """)
        
        print(f"Found {len(class_options)} classes.")

        for class_opt in class_options:
            class_name = class_opt['text']
            class_val = class_opt['value']
            print(f"\nProcessing {class_name}...")
            
            page.select_option('select[name="tclass"]', class_val)
            time.sleep(1) 
            
            subject_options = page.eval_on_selector_all('select[name="tsubject"] option', """
                options => options.map(o => ({text: o.text, value: o.value}))
                                  .filter(o => o.value !== '' && o.value !== '0' && o.value !== '-1' && !o.text.includes('Select'))
            """)
            
            if not subject_options:
                continue

            for subj_opt in subject_options:
                subj_name = subj_opt['text']
                subj_val = subj_opt['value']
                print(f"  Processing Subject: {subj_name}...")
                
                page.select_option('select[name="tsubject"]', subj_val)
                time.sleep(1)
                
                book_options = page.eval_on_selector_all('select[name="tbook"] option', """
                    options => options.map(o => ({text: o.text, value: o.value}))
                                      .filter(o => o.value !== '' && o.value !== '0' && o.value !== '-1' && !o.text.includes('Select'))
                """)
                
                if not book_options:
                    continue
                    
                for book_opt in book_options:
                    book_title = book_opt['text']
                    book_val = book_opt['value']
                    
                    try:
                        params_part = book_val.split('?')[1]
                        book_code = params_part.split('=')[0]
                    except IndexError:
                        continue
                        
                    print(f"    Found Book: {book_title} (Code: {book_code})")
                    
                    zip_url = f"https://ncert.nic.in/textbook/pdf/{book_code}dd.zip"
                    
                    safe_class = sanitize_filename(class_name)
                    safe_subj = sanitize_filename(subj_name)
                    safe_book = sanitize_filename(book_title)
                    
                    # Store zip in the book folder itself or a parent?
                    # Let's clean the folder structure: downloads/Class/Subject/Book/
                    book_dir = os.path.join(DOWNLOAD_DIR, safe_class, safe_subj, safe_book)
                    ensure_dir(book_dir)
                    
                    zip_filename = f"{safe_book}.zip"
                    zip_filepath = os.path.join(book_dir, zip_filename)
                    
                    # Download and Process
                    if download_file(zip_url, zip_filepath):
                        # If downloaded (or existed), try to unzip and process
                        # We might want to avoid re-unzipping if files exist, but for now simple matches
                        process_zip_file(zip_filepath, book_dir)

        browser.close()

if __name__ == "__main__":
    main()
