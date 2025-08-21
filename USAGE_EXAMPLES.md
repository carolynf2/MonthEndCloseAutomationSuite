# Month-End Close Automation Suite - Usage Examples

This guide provides practical examples and step-by-step instructions for using the Month-End Close Automation Suite.

## 📋 Table of Contents

1. [Getting Started](#getting-started)
2. [Basic Operations](#basic-operations)
3. [Advanced Workflows](#advanced-workflows)
4. [Customization Examples](#customization-examples)
5. [Troubleshooting Scenarios](#troubleshooting-scenarios)
6. [Integration Examples](#integration-examples)

## 🚀 Getting Started

### Example 1: First-Time Setup

```bash
# Step 1: Initialize the database with sample data
python main.py setup --sample-data

# Expected Output:
# Setting up database...
# Generating sample data...
# Created 27 accounts
# Created 4 automated journal rules
# Created 3 validation rules
# Created 10 checklist items
# Generated 500 transactions
# Sample data generation complete!
# Setup completed successfully!
```

### Example 2: Verify Installation

```bash
# Check what was created
python main.py reports --period 2024-01 --reports trial_balance

# Expected Output:
# Generating reports for period 2024-01...
# trial_balance: trial_balance_2024-01.csv
```

## 🔧 Basic Operations

### Example 3: Run Individual Components

```bash
# 1. Run journal automation only
python main.py journal --period 2024-08

# Expected Output:
# Running journal automation for period 2024-08...
# Processed 4 automated entries
# Total amount: $2200.0

# 2. Validate balances
python main.py validate --period 2024-08

# Expected Output:
# Running balance validation for period 2024-08...
# Validation Status: PASS
# Passed: 15
# Failed: 0
# Warnings: 2

# 3. Generate specific reports
python main.py reports --period 2024-08 --reports balance_sheet income_statement

# Expected Output:
# Generating reports for period 2024-08...
# balance_sheet: balance_sheet_2024-08.csv
# income_statement: income_statement_2024-08.csv
```

### Example 4: Complete Automated Month-End Close

```bash
python main.py run --period 2024-08 --auto

# Expected Output:
# Running month-end close for period 2024-08...
# Month-end close completed
# Process ID: 1
# Trial Balance: Balanced
# Validation: PASS (18/20 passed)
```

### Example 5: Monitor Process Progress

```bash
# Check status of a running process
python main.py status --process-id 1

# Expected Output:
# Process 1 Status: COMPLETED
# Period: 2024-08
# Progress: 100.0% (10/10)
```

## 🔄 Advanced Workflows

### Example 6: Multi-Period Processing

```bash
# Process multiple periods in sequence
for period in 2024-01 2024-02 2024-03; do
    echo "Processing period $period"
    python main.py run --period $period --auto
    if [ $? -ne 0 ]; then
        echo "Error processing $period"
        break
    fi
done
```

### Example 7: Staged Month-End Close

```bash
# Stage 1: Pre-close validation
echo "Stage 1: Pre-close validation"
python main.py validate --period 2024-08
if [ $? -ne 0 ]; then
    echo "Validation failed - fix issues before proceeding"
    exit 1
fi

# Stage 2: Automated entries
echo "Stage 2: Automated journal entries"
python main.py journal --period 2024-08

# Stage 3: Manual review pause
echo "Stage 3: Review automated entries before proceeding"
read -p "Press Enter to continue with report generation..."

# Stage 4: Generate reports
echo "Stage 4: Generate financial reports"
python main.py reports --period 2024-08

# Stage 5: Final close
echo "Stage 5: Complete month-end close"
python main.py run --period 2024-08 --auto
```

### Example 8: Debug Mode Processing

```bash
# Run with detailed debugging
python main.py run --period 2024-08 --auto --log-level DEBUG

# Check the log file for detailed information
cat month_end_automation_20240821.log | grep ERROR
```

## ⚙️ Customization Examples

### Example 9: Add Custom Automation Rule

```python
# custom_rules.py - Add new automation rule
import sqlite3

def add_software_amortization_rule():
    conn = sqlite3.connect('accounting.db')
    cursor = conn.cursor()
    
    # Add new account for software licenses
    cursor.execute("""
        INSERT OR IGNORE INTO accounts 
        (account_code, account_name, account_type, account_subtype, requires_closing)
        VALUES ('1350', 'Software Licenses', 'ASSET', 'CURRENT_ASSET', FALSE)
    """)
    
    cursor.execute("""
        INSERT OR IGNORE INTO accounts 
        (account_code, account_name, account_type, account_subtype, requires_closing)
        VALUES ('6800', 'Software Amortization Expense', 'EXPENSE', 'OPERATING_EXPENSE', TRUE)
    """)
    
    # Add automation rule
    cursor.execute("""
        INSERT INTO auto_journal_rules (
            rule_name, rule_type, frequency, 
            source_account_id, target_account_id,
            calculation_method, calculation_value,
            description_template
        ) VALUES (
            'Monthly Software Amortization',
            'PREPAID',
            'MONTHLY',
            (SELECT account_id FROM accounts WHERE account_code = '1350'),
            (SELECT account_id FROM accounts WHERE account_code = '6800'),
            'FIXED_AMOUNT',
            500.00,
            'Auto: Software license amortization'
        )
    """)
    
    conn.commit()
    conn.close()
    print("Added software amortization rule")

if __name__ == "__main__":
    add_software_amortization_rule()
```

### Example 10: Custom Validation Rule

```python
# custom_validation.py - Add custom validation
import sqlite3

def add_inventory_validation():
    conn = sqlite3.connect('accounting.db')
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO validation_rules (
            rule_name, rule_type, validation_query,
            expected_result, tolerance_amount, severity, description
        ) VALUES (
            'Inventory Minimum Threshold',
            'BALANCE_CHECK',
            'SELECT SUM(debit_amount) - SUM(credit_amount) FROM journal_entries j JOIN accounts a ON j.account_id = a.account_id JOIN transactions t ON j.transaction_id = t.transaction_id WHERE a.account_code = "1200" AND t.fiscal_period = ?',
            '>=5000',
            0,
            'WARNING',
            'Inventory should maintain minimum $5,000 balance'
        )
    """)
    
    conn.commit()
    conn.close()
    print("Added inventory validation rule")

if __name__ == "__main__":
    add_inventory_validation()
```

### Example 11: Custom Report Export

```python
# custom_export.py - Export reports to Excel
from report_generator import ReportGenerator
import pandas as pd

def export_to_excel(fiscal_period):
    generator = ReportGenerator()
    
    # Generate reports
    trial_balance = generator.generate_trial_balance(fiscal_period)
    balance_sheet = generator.generate_balance_sheet(fiscal_period)
    income_statement = generator.generate_income_statement(fiscal_period)
    
    # Create Excel file with multiple sheets
    filename = f"financial_reports_{fiscal_period}.xlsx"
    with pd.ExcelWriter(filename, engine='openpyxl') as writer:
        
        # Trial Balance sheet
        tb_df = pd.DataFrame(trial_balance['lines'])
        tb_df.to_excel(writer, sheet_name='Trial Balance', index=False)
        
        # Balance Sheet sheet
        bs_data = []
        for asset in balance_sheet['assets']['current_assets']['items']:
            bs_data.append(['Current Assets', asset['account_name'], asset['balance']])
        bs_df = pd.DataFrame(bs_data, columns=['Category', 'Account', 'Amount'])
        bs_df.to_excel(writer, sheet_name='Balance Sheet', index=False)
        
        # Income Statement sheet
        is_data = []
        for revenue in income_statement['revenue']['operating_revenue']['items']:
            is_data.append(['Revenue', revenue['account_name'], revenue['current_period']])
        is_df = pd.DataFrame(is_data, columns=['Category', 'Account', 'Amount'])
        is_df.to_excel(writer, sheet_name='Income Statement', index=False)
    
    generator.close()
    print(f"Excel report created: {filename}")

if __name__ == "__main__":
    export_to_excel("2024-08")
```

## 🛠️ Troubleshooting Scenarios

### Example 12: Fix Trial Balance Issues

```bash
# Scenario: Trial balance is out of balance
python main.py validate --period 2024-08

# Expected Output might show:
# Validation Status: FAIL
# Trial balance is out of balance by $100.50

# Debug steps:
echo "1. Check for incomplete transactions"
sqlite3 accounting.db "
SELECT t.transaction_number, t.description, 
       SUM(j.debit_amount) as debits, 
       SUM(j.credit_amount) as credits
FROM transactions t
JOIN journal_entries j ON t.transaction_id = j.transaction_id
WHERE t.fiscal_period = '2024-08'
GROUP BY t.transaction_id
HAVING ABS(debits - credits) > 0.01
"

echo "2. Check for missing journal entries"
sqlite3 accounting.db "
SELECT * FROM transactions t
LEFT JOIN journal_entries j ON t.transaction_id = j.transaction_id
WHERE j.entry_id IS NULL AND t.fiscal_period = '2024-08'
"
```

### Example 13: Handle Database Corruption

```bash
# Scenario: Database appears corrupted
echo "Checking database integrity..."
sqlite3 accounting.db "PRAGMA integrity_check;"

# If corruption is found, restore from backup
if [ -f "backups/accounting_backup_20240820.db" ]; then
    echo "Restoring from backup..."
    cp "backups/accounting_backup_20240820.db" accounting.db
    echo "Database restored"
else
    echo "No backup found - regenerating sample data"
    python main.py setup --sample-data
fi
```

### Example 14: Performance Optimization

```python
# performance_check.py - Check database performance
import sqlite3
import time

def analyze_performance():
    conn = sqlite3.connect('accounting.db')
    cursor = conn.cursor()
    
    # Check table sizes
    print("Table sizes:")
    tables = ['accounts', 'transactions', 'journal_entries', 'account_balances']
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        count = cursor.fetchone()[0]
        print(f"  {table}: {count:,} records")
    
    # Test query performance
    print("\nQuery performance:")
    start_time = time.time()
    cursor.execute("""
        SELECT SUM(debit_amount), SUM(credit_amount) 
        FROM journal_entries j
        JOIN transactions t ON j.transaction_id = t.transaction_id
        WHERE t.fiscal_period = '2024-08'
    """)
    result = cursor.fetchone()
    end_time = time.time()
    
    print(f"  Trial balance query: {end_time - start_time:.3f} seconds")
    print(f"  Total debits: ${result[0]:,.2f}")
    print(f"  Total credits: ${result[1]:,.2f}")
    
    # Check for missing indexes
    cursor.execute("SELECT name FROM sqlite_master WHERE type='index'")
    indexes = [row[0] for row in cursor.fetchall()]
    print(f"\nIndexes found: {len(indexes)}")
    
    conn.close()

if __name__ == "__main__":
    analyze_performance()
```

## 🔗 Integration Examples

### Example 15: Batch Processing Script

```bash
#!/bin/bash
# batch_process.sh - Process multiple companies

companies=("company_a" "company_b" "company_c")
period="2024-08"

for company in "${companies[@]}"; do
    echo "Processing $company for period $period"
    
    # Use separate database for each company
    db_file="${company}_accounting.db"
    
    # Run month-end close
    python main.py run --period $period --db $db_file --auto
    
    if [ $? -eq 0 ]; then
        echo "$company processed successfully"
        
        # Archive reports
        mkdir -p "reports/$company/$period"
        mv *_${period}.csv "reports/$company/$period/"
        
    else
        echo "Error processing $company"
    fi
done

echo "Batch processing complete"
```

### Example 16: Email Report Integration

```python
# email_reports.py - Email reports after month-end close
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import os
from main import MonthEndAutomation

def email_reports(fiscal_period, recipients):
    # Run month-end close
    automation = MonthEndAutomation()
    results = automation.run_month_end_close(fiscal_period, auto_run=True)
    
    if not results['success']:
        print(f"Month-end close failed: {results.get('error')}")
        return
    
    # Setup email
    msg = MIMEMultipart()
    msg['From'] = "accounting@company.com"
    msg['To'] = ", ".join(recipients)
    msg['Subject'] = f"Month-End Close Complete - {fiscal_period}"
    
    # Email body
    body = f"""
    Month-end close for {fiscal_period} has been completed successfully.
    
    Process ID: {results['process_id']}
    
    Reports:
    """
    
    # Attach CSV reports
    report_files = [
        f"trial_balance_{fiscal_period}.csv",
        f"balance_sheet_{fiscal_period}.csv",
        f"income_statement_{fiscal_period}.csv"
    ]
    
    for filename in report_files:
        if os.path.exists(filename):
            body += f"- {filename}\n"
            
            # Attach file
            with open(filename, "rb") as attachment:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment.read())
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {filename}'
                )
                msg.attach(part)
    
    msg.attach(MIMEText(body, 'plain'))
    
    # Send email
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login("accounting@company.com", "your-app-password")
        server.sendmail(msg['From'], recipients, msg.as_string())
        server.quit()
        print(f"Reports emailed to {recipients}")
    except Exception as e:
        print(f"Failed to send email: {e}")

if __name__ == "__main__":
    email_reports("2024-08", ["controller@company.com", "cfo@company.com"])
```

### Example 17: Web Dashboard Integration

```python
# dashboard.py - Simple web dashboard using Flask
from flask import Flask, render_template, jsonify
from main import MonthEndAutomation
import sqlite3
from datetime import datetime

app = Flask(__name__)

@app.route('/')
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/status/<period>')
def get_status(period):
    conn = sqlite3.connect('accounting.db')
    cursor = conn.cursor()
    
    # Get latest process for period
    cursor.execute("""
        SELECT execution_id, status, start_time, end_time
        FROM process_execution
        WHERE fiscal_period = ?
        ORDER BY execution_id DESC
        LIMIT 1
    """, (period,))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return jsonify({
            'process_id': result[0],
            'status': result[1],
            'start_time': result[2],
            'end_time': result[3]
        })
    else:
        return jsonify({'status': 'No process found'})

@app.route('/api/run/<period>')
def run_close(period):
    automation = MonthEndAutomation(log_level="ERROR")
    results = automation.run_month_end_close(period, auto_run=True)
    return jsonify(results)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
```

### Example 18: Scheduled Automation

```python
# scheduler.py - Schedule automated month-end close
import schedule
import time
from datetime import datetime
from main import MonthEndAutomation

def run_month_end_close():
    current_period = datetime.now().strftime("%Y-%m")
    print(f"Starting scheduled month-end close for {current_period}")
    
    automation = MonthEndAutomation()
    results = automation.run_month_end_close(current_period, auto_run=True)
    
    if results['success']:
        print(f"Month-end close completed successfully")
    else:
        print(f"Month-end close failed: {results.get('error')}")

# Schedule to run on the 1st of each month at 9 AM
schedule.every().month.at("09:00").do(run_month_end_close)

print("Scheduler started. Waiting for month-end close schedule...")
while True:
    schedule.run_pending()
    time.sleep(3600)  # Check every hour
```

## 📊 Real-World Scenarios

### Example 19: Year-End Processing

```bash
# year_end_close.sh - Complete year-end close process
#!/bin/bash

year="2024"
echo "Starting year-end close for $year"

# Process each month to ensure all are closed
for month in {01..12}; do
    period="${year}-${month}"
    echo "Processing $period"
    
    python main.py run --period $period --auto
    if [ $? -ne 0 ]; then
        echo "Error in $period - stopping year-end close"
        exit 1
    fi
done

# Generate year-end reports
echo "Generating year-end reports"
python main.py reports --period "$year-12"

# Create year-end backup
echo "Creating year-end backup"
cp accounting.db "backups/year_end_${year}_backup.db"

echo "Year-end close complete for $year"
```

### Example 20: Multi-Entity Consolidation

```python
# consolidation.py - Consolidate multiple entities
import sqlite3
import pandas as pd
from report_generator import ReportGenerator

def consolidate_entities(entities, fiscal_period):
    consolidated_tb = []
    
    for entity in entities:
        print(f"Processing {entity['name']}")
        
        # Generate trial balance for each entity
        generator = ReportGenerator(entity['database'])
        tb = generator.generate_trial_balance(fiscal_period)
        generator.close()
        
        # Add entity column
        for line in tb['lines']:
            line['entity'] = entity['name']
            consolidated_tb.append(line)
    
    # Create consolidated DataFrame
    df = pd.DataFrame(consolidated_tb)
    
    # Group by account and sum balances
    consolidated = df.groupby(['account_code', 'account_name']).agg({
        'debit_balance': 'sum',
        'credit_balance': 'sum'
    }).reset_index()
    
    # Export consolidated trial balance
    filename = f"consolidated_trial_balance_{fiscal_period}.xlsx"
    with pd.ExcelWriter(filename) as writer:
        consolidated.to_excel(writer, sheet_name='Consolidated', index=False)
        df.to_excel(writer, sheet_name='Detail by Entity', index=False)
    
    print(f"Consolidated report created: {filename}")

if __name__ == "__main__":
    entities = [
        {'name': 'Company A', 'database': 'company_a.db'},
        {'name': 'Company B', 'database': 'company_b.db'},
        {'name': 'Company C', 'database': 'company_c.db'}
    ]
    
    consolidate_entities(entities, "2024-08")
```

---

## 🎯 Next Steps

After working through these examples:

1. **Customize for your organization**: Modify account codes, rules, and processes
2. **Set up automation**: Implement scheduled processing for your month-end cycle
3. **Create backups**: Establish regular backup procedures
4. **Train your team**: Share these examples with your accounting team
5. **Monitor performance**: Use the performance analysis tools regularly

For more advanced usage and customization, refer to the individual module documentation and the comprehensive test suite in `test_suite.py`.