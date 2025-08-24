import json
import random
import time
import sqlite3
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from utils import handle_login, get_input_box, get_latest_response

# Main ETL pipeline
def etl_pipeline(driver, queries, email, password):
    driver.get("https://copilot.microsoft.com/")
    wait = WebDriverWait(driver, 30)
    
    # Handle login
    if not handle_login(driver, wait, email, password):
        print("ETL aborted due to login failure.")
        return
    
    print("Login successful, starting ETL pipeline.")
    # Wait for page to fully load
    time.sleep(5)
    
    data = []
    
    for query in queries:
        print(f"Processing query: {query}")
        # Extract: Send query
        input_box = get_input_box(driver, wait)
        if not input_box:
            print(f"Failed to locate input box for query '{query}'. Skipping.")
            continue
        print(f"Input box found, attempting to clear and send '{query}'.")
        try:
            input_box.clear()
            input_box.send_keys(query + Keys.ENTER)
            print(f"Query '{query}' sent. Waiting for response...")
        except Exception as e:
            print(f"Error sending query '{query}': {e}")
            continue
        
        # Wait for response using Shadow DOM polling
        print(f"Polling for response to '{query}'...")
        max_wait = 60  # seconds
        poll_interval = 2
        elapsed = 0
        response_text = ""
        while elapsed < max_wait:
            response_text = get_latest_response(driver, wait)
            if response_text and len(response_text.strip()) > 10:
                print(f"Response detected for query '{query}'.")
                break
            time.sleep(poll_interval)
            elapsed += poll_interval
        if not response_text or len(response_text.strip()) <= 10:
            print(f"No valid response detected for '{query}' after {max_wait} seconds. Skipping.")
            continue
        print(f"Raw response text for '{query}': '{response_text}'")
        # Rate limiting: Random delay 10-30 seconds
        delay = random.uniform(15, 40)
        print(f"Waiting for {delay:.2f} seconds for response to '{query}'...")
        time.sleep(delay)
        
        # Transform: Clean the response (strip extra spaces, newlines)
        cleaned_response = ' '.join(response_text.split()).strip()
        print(f"Cleaned response for '{query}': '{cleaned_response}'")
        
        # Basic analysis: Word count and length
        word_count = len(cleaned_response.split())
        char_length = len(cleaned_response)
        
        # Collect data
        entry = {
            "query": query,
            "response": cleaned_response,
            "word_count": word_count,
            "char_length": char_length
        }
        data.append(entry)
        print(f"Added entry to data: {entry}")
        print(f"Processed query: {query}, Response length: {char_length} chars")
    
    print(f"ETL complete. Total entries collected: {len(data)}")
    print(f"Data preview: {data}")

    # Only save if there is at least one valid response (non-empty response)
    valid_data = [entry for entry in data if entry["response"]]
    if not valid_data:
        print("No valid responses collected. Nothing will be saved to JSON or SQLite.")
        return

    print(f"Saving {len(valid_data)} valid entries to files...")
    print(f"Valid data preview: {valid_data}")

    # Load to JSON
    try:
        with open("responses.json", "w", encoding="utf-8") as f:
            json.dump(valid_data, f, ensure_ascii=False, indent=4)
        print("Data saved to responses.json")
    except Exception as e:
        print(f"Error saving to JSON: {e}")

    # Load to SQLite database
    try:
        conn = sqlite3.connect("copilot_data.db")
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS responses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT,
                response TEXT,
                word_count INTEGER,
                char_length INTEGER
            )
        ''')
        for entry in valid_data:
            cursor.execute('''
                INSERT INTO responses (query, response, word_count, char_length)
                VALUES (?, ?, ?, ?)
            ''', (entry["query"], entry["response"], entry["word_count"], entry["char_length"]))
        conn.commit()
        conn.close()
        print("Data saved to copilot_data.db")
    except Exception as e:
        print(f"Error saving to SQLite: {e}")