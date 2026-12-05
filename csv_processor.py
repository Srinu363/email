"""
CSV Processor Module
Handles CSV and Excel file upload, validation, and recipient data extraction.
Uses built-in regex for email validation (no external dependencies).
"""

import csv
import io
import os
import re


class FileProcessor:
    """Process and validate CSV/Excel files for email campaigns."""

    REQUIRED_COLUMNS = ['Name', 'Email']
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

    # Supported file extensions
    SUPPORTED_EXTENSIONS = {'.csv', '.xls', '.xlsx', '.xlsm', '.xltx', '.xltm'}

    # Simple email regex for validation
    EMAIL_REGEX = re.compile(
        r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    )

    def __init__(self, file_path=None, file_content=None, filename=None):
        """Initialize with either file path or file content."""
        self.file_path = file_path
        self.file_content = file_content
        self.filename = filename or (file_path and os.path.basename(file_path) if file_path else None)
        self.recipients = []
        self.errors = []
        self.warnings = []
        self.file_type = None

    def validate_and_process(self):
        """Main method to validate and process file data."""
        self.errors = []
        self.warnings = []
        self.recipients = []

        if self.file_path:
            self._process_file()
        elif self.file_content:
            self._process_content()
        else:
            self.errors.append("No file provided")
            return False

        if self.errors:
            return False

        return True

    def _get_file_extension(self):
        """Get the file extension in lowercase."""
        if not self.filename:
            return ''
        _, ext = os.path.splitext(self.filename.lower())
        return ext

    def _is_excel_file(self):
        """Check if the file is an Excel file."""
        ext = self._get_file_extension()
        return ext in {'.xls', '.xlsx', '.xlsm', '.xltx', '.xltm'}

    def _is_csv_file(self):
        """Check if the file is a CSV file."""
        ext = self._get_file_extension()
        return ext == '.csv' or ext == ''

    def _validate_email_format(self, email):
        """Validate email format using built-in regex."""
        return bool(self.EMAIL_REGEX.match(email.strip()))

    def _process_file(self):
        """Process file from file path."""
        if not self.file_path:
            self.errors.append("File path not provided")
            return False

        if not os.path.exists(self.file_path):
            self.errors.append("File not found")
            return False

        file_size = os.path.getsize(self.file_path)
        if file_size > self.MAX_FILE_SIZE:
            self.errors.append(f"File too large. Maximum size is {self.MAX_FILE_SIZE // (1024*1024)}MB")
            return False

        ext = self._get_file_extension()

        if ext in {'.xls', '.xlsx', '.xlsm', '.xltx', '.xltm'}:
            self.file_type = 'excel'
            return self._process_excel_file(self.file_path)

        self.file_type = 'csv'
        try:
            with open(self.file_path, 'r', encoding='utf-8-sig', newline='') as f:
                self._process_csv_reader(f)
            return
        except UnicodeDecodeError:
            try:
                with open(self.file_path, 'r', encoding='latin-1', newline='') as f:
                    self._process_csv_reader(f)
                return
            except Exception as e:
                self.errors.append(f"Error reading file: {str(e)}")
                return
        except Exception as e:
            self.errors.append(f"Error processing file: {str(e)}")
            return

    def _process_content(self):
        """Process file from content string or bytes."""
        if not self.file_content:
            self.errors.append("No file content provided")
            return False

        ext = self._get_file_extension()

        if ext in {'.xls', '.xlsx', '.xlsm', '.xltx', '.xltm'}:
            self.file_type = 'excel'
            if isinstance(self.file_content, str):
                self.errors.append("Excel files must be uploaded as binary")
                return False
            return self._process_excel_from_bytes(self.file_content)

        self.file_type = 'csv'
        if isinstance(self.file_content, bytes):
            try:
                content = self.file_content.decode('utf-8-sig')
            except UnicodeDecodeError:
                content = self.file_content.decode('latin-1')
            self.file_content = content
        else:
            self.file_content = self.file_content.lstrip('﻿')

        try:
            f = io.StringIO(self.file_content)
            self._process_csv_reader(f)
        except Exception as e:
            self.errors.append(f"Error processing content: {str(e)}")

    def _process_excel_file(self, file_path):
        """Process Excel file from file path."""
        try:
            import openpyxl
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            ws = wb.active
            self._process_excel_worksheet(ws)
            wb.close()
        except ImportError:
            self.errors.append("Excel support requires 'openpyxl' package. Install with: pip install openpyxl")
        except Exception as e:
            self.errors.append(f"Error reading Excel file: {str(e)}")

    def _process_excel_from_bytes(self, file_content):
        """Process Excel file from bytes content."""
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(file_content), read_only=True, data_only=True)
            ws = wb.active
            self._process_excel_worksheet(ws)
            wb.close()
        except ImportError:
            self.errors.append("Excel support requires 'openpyxl' package. Install with: pip install openpyxl")
        except Exception as e:
            self.errors.append(f"Error reading Excel file: {str(e)}")

    def _process_excel_worksheet(self, ws):
        """Process openpyxl worksheet."""
        headers = []
        for cell in ws[1]:
            headers.append(str(cell.value).strip() if cell.value is not None else '')

        if not any(headers):
            self.errors.append("Excel file has no headers")
            return

        # Find required columns by name (case-insensitive, substring match)
        name_col = None
        email_col = None
        for col_idx, header in enumerate(headers):
            header_lower = header.lower()
            if 'name' in header_lower and name_col is None:
                name_col = col_idx
            if 'email' in header_lower and email_col is None:
                email_col = col_idx

        if name_col is None:
            self.errors.append("Name column not found in Excel file")
            return
        if email_col is None:
            self.errors.append("Email column not found in Excel file")
            return

        seen_emails = set()
        row_num = 1

        for row in ws.iter_rows(min_row=2, values_only=True):
            row_num += 1

            if not any(row):
                continue

            name = None
            email = None

            if name_col is not None and len(row) > name_col:
                name_val = row[name_col]
                if name_val is not None:
                    name = str(name_val).strip()

            if email_col is not None and len(row) > email_col:
                raw_email = row[email_col]
                if raw_email is not None:
                    email = str(raw_email).strip()

            if not name and not email:
                continue

            if not name:
                self.errors.append(f"Row {row_num}: Name is required")
                continue

            if not email:
                self.errors.append(f"Row {row_num}: Email is required for {name}")
                continue

            if not self._validate_email_format(email):
                self.errors.append(f"Row {row_num}: Invalid email '{email}'")
                continue

            if email.lower() in seen_emails:
                self.warnings.append(f"Row {row_num}: Duplicate email '{email}' skipped")
                continue

            seen_emails.add(email.lower())

            self.recipients.append({
                'name': name,
                'email': email,
                'row_number': row_num
            })

    def _process_csv_reader(self, file_obj):
        """Process CSV using csv reader."""
        try:
            reader = csv.DictReader(file_obj)

            if not reader.fieldnames:
                self.errors.append("CSV file is empty or has no headers")
                return

            fieldnames = [name.strip() for name in reader.fieldnames]
            lower_fieldnames = [name.lower() for name in fieldnames if name]

            missing_columns = [
                col for col in self.REQUIRED_COLUMNS
                if col.lower() not in lower_fieldnames
            ]

            if missing_columns:
                self.errors.append(f"Missing required columns: {', '.join(missing_columns)}")
                return

            name_field = next((n for n in fieldnames if n.lower() == 'name'), 'Name')
            email_field = next((n for n in fieldnames if n.lower() == 'email'), 'Email')

            seen_emails = set()
            row_num = 1

            for row in reader:
                row_num += 1

                name = self._get_cell_value(row, name_field)
                email = self._get_cell_value(row, email_field)

                if not name and not email:
                    self.warnings.append(f"Row {row_num}: Empty row skipped")
                    continue

                if not name:
                    self.errors.append(f"Row {row_num}: Name is required")
                    continue

                name = name.strip()
                if not name:
                    self.warnings.append(f"Row {row_num}: Name is empty")
                    continue

                if not email:
                    self.errors.append(f"Row {row_num}: Email is required for {name}")
                    continue

                email = email.strip()

                if not self._validate_email_format(email):
                    self.errors.append(f"Row {row_num}: Invalid email '{email}'")
                    continue

                if email.lower() in seen_emails:
                    self.warnings.append(f"Row {row_num}: Duplicate email '{email}' skipped")
                    continue

                seen_emails.add(email.lower())

                self.recipients.append({
                    'name': name,
                    'email': email,
                    'row_number': row_num
                })

        except csv.Error as e:
            self.errors.append(f"CSV parsing error: {str(e)}")

    def _get_cell_value(self, row, key):
        """Get cell value from row, handling various formats."""
        if key in row and row[key] is not None:
            return row[key]
        for k in row:
            if k and k.strip() and k.strip().lower() == key.lower():
                return row[k]
        return ''

    def get_recipients(self):
        """Return list of validated recipients."""
        return self.recipients

    def has_errors(self):
        """Check if there are validation errors."""
        return len(self.errors) > 0

    def get_errors(self):
        """Return list of validation errors."""
        return self.errors

    def get_warnings(self):
        """Return list of validation warnings."""
        return self.warnings

    def get_file_type(self):
        """Return the detected file type (csv or excel)."""
        return self.file_type


CSVProcessor = FileProcessor


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        processor = CSVProcessor(file_path=sys.argv[1])
        if processor.validate_and_process():
            print(f"Valid file with {len(processor.get_recipients())} recipients")
            for r in processor.get_recipients()[:5]:
                print(f"  {r['name']} <{r['email']}>")
        else:
            print("Validation errors:")
            for e in processor.get_errors():
                print(f"  {e}")
            for w in processor.get_warnings():
                print(f"  WARNING: {w}")
