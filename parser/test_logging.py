"""
Test script to demonstrate logging in styles_table.py
"""
import sys
sys.path.insert(0, 'src')

from styles_table import StylesTable
from logger_config import setup_logging

# Example key_dict from user's problem
test_key = {
    'bCs': '0',
    'bold': False,
    'cs_bold': False,
    'eastAsia': False,
    'font': 'Monotype Hadassah',
    'font_size': 457200,
    'hint_cs': False,
    'style': 's02',
    'szCs': '72'
}

print("=" * 80)
print("EXAMPLE 1: Default logging (INFO level)")
print("=" * 80)

# Initialize with default INFO level
setup_logging(debug=False)
styles = StylesTable(csv_file="styles.csv", separate_files=True)

# Perform a lookup
print("\n--- Performing lookup ---")
result = styles.lookup(test_key, first_text="שלום עולם", context="test context")
print(f"Lookup result: {result}")

print("\n" + "=" * 80)
print("EXAMPLE 2: Debug logging enabled")
print("=" * 80)

# Re-initialize with DEBUG level
setup_logging(debug=True)
styles2 = StylesTable(csv_file="styles.csv", separate_files=True)

# Perform a lookup with debug enabled
print("\n--- Performing lookup with DEBUG ---")
result2 = styles2.lookup(test_key, first_text="שלום עולם", context="test context")
print(f"Lookup result: {result2}")

print("\n" + "=" * 80)
print("Note: All messages are also written to 'parser.log'")
print("=" * 80)
