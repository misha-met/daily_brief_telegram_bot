import json
import os

PREFERENCES_FILE = "preferences.json"

def load_preferences():
    """Loads preferences from the JSON file. Returns an empty dict if file doesn't exist."""
    if not os.path.exists(PREFERENCES_FILE):
        return {"interests": [], "exclusions": []}
    try:
        with open(PREFERENCES_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {"interests": [], "exclusions": []}

def save_preferences(preferences):
    """Saves the given preferences dictionary to the JSON file."""
    try:
        with open(PREFERENCES_FILE, "w") as f:
            json.dump(preferences, f, indent=2)
    except IOError as e:
        print(f"Error saving preferences: {e}")

def add_interest(keyword: str):
    """Adds a single keyword to the interests list."""
    prefs = load_preferences()
    if keyword not in prefs["interests"]:
        prefs["interests"].append(keyword)
        save_preferences(prefs)
    return prefs

def add_exclusion(keyword: str):
    """Adds a single keyword to the exclusions list."""
    prefs = load_preferences()
    if keyword not in prefs["exclusions"]:
        prefs["exclusions"].append(keyword)
        save_preferences(prefs)
    return prefs

def get_all_preferences():
    """Returns the current preferences."""
    return load_preferences()
