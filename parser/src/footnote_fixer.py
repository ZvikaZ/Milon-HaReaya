"""
Automatic footnote problem fixer for multicol.

Two-pass system:
1. First compilation detects problematic footnotes via log warnings
2. Second compilation inserts protective commands at those locations
"""

import re
from typing import List, Tuple


class FootnoteFixer:
    def __init__(self, log_file="tex/milon.log"):
        self.log_file = log_file
        self.problematic_lines = []

    def parse_log_warnings(self) -> List[Tuple[str, int]]:
        """
        Parse multicol warnings from log file.

        Returns:
            List of (page, line_number) tuples where footnotes might be wrong
        """
        warnings = []

        with open(self.log_file, 'r', encoding='utf-8') as f:
            log_content = f.read()

        # Pattern: "Footnotes on page X might be wrong on input line Y"
        pattern = r'Footnotes on page (.+?) might be wrong on input line (\d+)'

        for match in re.finditer(pattern, log_content):
            page = match.group(1).strip()
            line_num = int(match.group(2))
            warnings.append((page, line_num))

        return warnings

    def generate_fixes(self, warnings: List[Tuple[str, int]]) -> dict:
        """
        Generate fix strategies for each problematic line.

        Returns:
            Dict mapping line_number → fix_command
        """
        fixes = {}

        for page, line_num in warnings:
            # Strategy: Insert command BEFORE the problematic line
            # to force better page breaking

            # We'll insert this before the problematic content:
            # - needspace ensures minimum space available
            # - if not enough space, forces page break
            fix_command = r'\needspace{8cm}' + '\n'

            # Alternative strategies (can be selected based on patterns):
            # fix_command = r'\enlargethispage{-\baselineskip}' + '\n'
            # fix_command = r'\setcounter{collectmore}{-3}' + '\n'

            fixes[line_num] = fix_command

        return fixes

    def apply_fixes_to_content(self, content_lines: List[str], fixes: dict) -> List[str]:
        """
        Apply fixes to content.tex lines.

        Args:
            content_lines: Lines from content.tex
            fixes: Dict of line_number → fix_command

        Returns:
            Modified content lines
        """
        # Note: content.tex line numbers don't directly map to .log line numbers
        # because milon.tex includes content.tex around line 370
        # So we need to offset by approximately that amount

        MILON_TEX_INCLUDE_LINE = 370  # Approximate line where \include{content} appears

        fixed_lines = []

        for i, line in enumerate(content_lines):
            content_line_num = i + 1
            log_line_num = content_line_num + MILON_TEX_INCLUDE_LINE

            # If this line is problematic, insert fix before it
            if log_line_num in fixes:
                fixed_lines.append(f"% Auto-fix for footnote on line {log_line_num}\n")
                fixed_lines.append(fixes[log_line_num])

            fixed_lines.append(line)

        return fixed_lines


def auto_fix_footnotes():
    """
    Main function: Parse log, generate fixes, apply to content.tex
    """
    fixer = FootnoteFixer()

    # Parse warnings from first compilation
    warnings = fixer.parse_log_warnings()

    if not warnings:
        print("No footnote warnings found!")
        return False

    print(f"Found {len(warnings)} footnote warnings:")
    for page, line in warnings[:5]:  # Show first 5
        print(f"  Page {page}, line {line}")
    if len(warnings) > 5:
        print(f"  ... and {len(warnings) - 5} more")

    # Generate fix strategies
    fixes = fixer.generate_fixes(warnings)

    # Read current content.tex
    with open('tex/content.tex', 'r', encoding='utf-8') as f:
        content_lines = f.readlines()

    # Apply fixes
    fixed_content = fixer.apply_fixes_to_content(content_lines, fixes)

    # Write back
    with open('tex/content.tex', 'w', encoding='utf-8') as f:
        f.writelines(fixed_content)

    print(f"Applied {len(fixes)} fixes to content.tex")
    return True


if __name__ == "__main__":
    auto_fix_footnotes()
