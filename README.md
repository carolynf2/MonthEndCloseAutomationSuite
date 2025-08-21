# Month-End Close Automation Suite

A comprehensive Python and SQL-based automation system that streamlines month-end close processes for accounting departments. This suite automates journal entries, generates financial reports, validates account balances, and manages closing checklists with synthetic data for testing.

## 🌟 Features

### 🔄 **Automated Journal Entries**
- Configurable automation rules for recurring entries
- Depreciation, accruals, and prepaid amortizations
- Period closing entries for revenue and expense accounts
- Automatic calculation based on account balances or fixed amounts

### 📊 **Financial Reporting**
- Trial Balance with debit/credit validation
- Balance Sheet with asset/liability/equity breakdown
- Income Statement with revenue/expense categorization
- General Ledger with transaction details
- CSV export functionality for all reports

### ✅ **Balance Validation**
- Trial balance verification (debits = credits)
- Account-specific validation rules
- Financial ratio analysis
- Custom validation queries with tolerance settings
- Comprehensive validation reporting

### 📋 **Month-End Checklist Management**
- Automated and manual task tracking
- Dependency management between tasks
- Progress monitoring and status reporting
- Configurable checklist items with time estimates

### 🏗️ **Synthetic Data Generation**
- Realistic chart of accounts
- Sample transactions across multiple periods
- Automated journal rules and validation rules
- Complete test dataset for development and testing

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- SQLite3 (included with Python)
- No additional database server required

### Installation

1. **Download the suite files** to your working directory
2. **Install Python dependencies** (all modules use standard library)
3. **Set up the database and sample data**:

```bash
python main.py setup --sample-data
```

### Basic Usage

1. **Run a complete month-end close** (automated):
```bash
python main.py run --period 2024-08 --auto
```

2. **Run individual components**:
```bash
# Journal automation only
python main.py journal --period 2024-08

# Balance validation only
python main.py validate --period 2024-08

# Generate reports only
python main.py reports --period 2024-08
```

3. **Check process status**:
```bash
python main.py status --process-id 1
```

4. **Interactive mode**:
```bash
python main.py interactive
```

## 📁 Project Structure

```
month-end-automation/
├── main.py                      # Main orchestrator and CLI
├── database_schema.sql          # Database schema definition
├── synthetic_data_generator.py  # Sample data generation
├── journal_automation.py        # Automated journal entries
├── balance_validation.py        # Account balance validation
├── report_generator.py          # Financial report generation
├── checklist_manager.py         # Task checklist management
├── config.py                   # Configuration management
├── test_suite.py               # Comprehensive test suite
└── README.md                   # This file
```

## 🗃️ Database Schema

The system uses SQLite with the following key tables:

- **accounts**: Chart of accounts with types and subtypes
- **transactions**: General ledger transactions
- **journal_entries**: Individual debit/credit entries
- **auto_journal_rules**: Automation rules for recurring entries
- **validation_rules**: Custom balance validation rules
- **checklist_items**: Month-end close task definitions
- **process_execution**: Process tracking and history
- **account_balances**: Pre-calculated balances for performance

## ⚙️ Configuration

Create a `config.json` file to customize settings:

```json
{
  "database": {
    "path": "accounting.db",
    "backup_path": "backups/",
    "auto_backup": true
  },
  "automation": {
    "auto_run_journal_entries": true,
    "auto_run_depreciation": true,
    "auto_run_accruals": true
  },
  "reports": {
    "output_format": "CSV",
    "output_path": "reports/",
    "currency_symbol": "$"
  },
  "validation": {
    "tolerance_amount": 0.01,
    "tolerance_percentage": 0.001
  }
}
```

Generate a sample configuration:
```bash
python config.py
```

## 🔧 Command Line Interface

### Main Commands

| Command | Description | Example |
|---------|-------------|---------|
| `setup` | Initialize database and sample data | `python main.py setup --sample-data` |
| `run` | Execute complete month-end close | `python main.py run --period 2024-08 --auto` |
| `journal` | Run journal automation only | `python main.py journal --period 2024-08` |
| `validate` | Run balance validation only | `python main.py validate --period 2024-08` |
| `reports` | Generate financial reports | `python main.py reports --period 2024-08` |
| `status` | Check process status | `python main.py status --process-id 1` |
| `interactive` | Start interactive mode | `python main.py interactive` |

### Options

| Option | Description | Default |
|--------|-------------|---------|
| `--period` | Fiscal period (YYYY-MM) | Current month |
| `--db` | Database file path | accounting.db |
| `--auto` | Run without manual intervention | False |
| `--sample-data` | Generate sample data during setup | False |
| `--log-level` | Logging level (DEBUG/INFO/WARNING/ERROR) | INFO |

## 📊 Sample Output

### Trial Balance Report
```
Trial Balance - 2024-08
Generated: 2024-08-21T10:30:00

Account Code | Account Name           | Debit    | Credit
1000         | Cash - Operating       | 25,000   |
1100         | Accounts Receivable    | 15,000   |
2000         | Accounts Payable       |          | 8,000
4000         | Sales Revenue          |          | 50,000
6000         | Salaries Expense       | 18,000   |

Total Debits:  $58,000
Total Credits: $58,000
Difference:    $0.00
```

### Process Status
```
Process 1 Status: RUNNING
Period: 2024-08
Progress: 70.0% (7/10)

Pending Items (3):
  - Review Bank Reconciliations (can start)
  - Final Review (waiting for dependencies)
  - Period Close (waiting for dependencies)
```

## 🔍 Automated Journal Entry Types

### Depreciation Entries
- **Equipment Depreciation**: Monthly depreciation based on fixed amounts
- **Building Depreciation**: Straight-line depreciation calculation
- **Accumulated Depreciation**: Automatic contra-asset entries

### Accrual Entries
- **Interest Expense**: Accrued interest on loans and debt
- **Utility Accruals**: Estimated utility expenses
- **Salary Accruals**: Unpaid salary expenses at month-end

### Prepaid Amortizations
- **Insurance Amortization**: Monthly insurance expense allocation
- **Rent Amortization**: Prepaid rent expense recognition
- **License Amortization**: Software and license cost allocation

### Closing Entries
- **Revenue Closing**: Close all revenue accounts to retained earnings
- **Expense Closing**: Close all expense accounts to retained earnings
- **Net Income Transfer**: Calculate and transfer net income

## 📈 Validation Rules

### Built-in Validations
- **Trial Balance**: Ensures debits equal credits
- **Cash Balance**: Validates positive cash balances
- **Accounts Receivable**: Checks for negative AR balances
- **Financial Ratios**: Current ratio, debt-to-equity analysis

### Custom Validation Rules
Define custom SQL queries for specific validation needs:

```sql
-- Example: Validate inventory balance is positive
SELECT SUM(debit_amount) - SUM(credit_amount) as balance
FROM journal_entries j 
JOIN accounts a ON j.account_id = a.account_id
WHERE a.account_code = '1200' AND t.fiscal_period = ?
```

## 🧪 Testing

Run the comprehensive test suite:

```bash
python test_suite.py
```

The test suite includes:
- Unit tests for all modules
- Integration tests for complete workflows
- Data consistency validation
- Error handling verification
- Performance benchmarks

### Test Coverage
- **Synthetic Data Generation**: Schema creation, account setup, transaction generation
- **Journal Automation**: Rule processing, entry creation, closing entries
- **Balance Validation**: Trial balance, account validation, custom rules
- **Report Generation**: All report types, CSV export, data accuracy
- **Checklist Management**: Process creation, task management, automation
- **Integration**: End-to-end month-end close process

## 🔒 Security Considerations

### Data Protection
- Local SQLite database (no network exposure)
- No external API calls or internet connectivity required
- All sensitive data stays within your organization

### Access Control
- File-system based security
- No user authentication system (relies on OS-level access)
- Audit trail through transaction logging

### Backup Strategy
```bash
# Manual backup
cp accounting.db backups/accounting_backup_$(date +%Y%m%d).db

# Automated backup (configure in config.json)
"database": {
  "auto_backup": true,
  "backup_path": "backups/"
}
```

## 🚨 Troubleshooting

### Common Issues

**1. Database Locked Error**
```bash
# Solution: Ensure no other processes are using the database
lsof accounting.db  # Check open file handles
```

**2. Trial Balance Not Balancing**
```bash
# Debug: Check for incomplete transactions
python main.py validate --period 2024-08
```

**3. Missing Reports**
```bash
# Check permissions and output directory
mkdir -p reports/
chmod 755 reports/
```

**4. Automation Rules Not Firing**
```bash
# Verify rules are active
sqlite3 accounting.db "SELECT * FROM auto_journal_rules WHERE is_active = 1"
```

### Debug Mode
Enable detailed logging:
```bash
python main.py run --period 2024-08 --log-level DEBUG
```

### Log Files
Check log files for detailed error information:
- `month_end_automation_YYYYMMDD.log`: Main application log
- Console output for immediate feedback

## 🔄 Typical Month-End Workflow

### 1. Pre-Close Preparation
```bash
# Verify data integrity
python main.py validate --period 2024-08

# Review account balances
python main.py reports --period 2024-08 --reports trial_balance
```

### 2. Automated Processing
```bash
# Run automated journal entries
python main.py journal --period 2024-08

# Execute full automated close
python main.py run --period 2024-08 --auto
```

### 3. Manual Review
```bash
# Check process status
python main.py status --process-id 1

# Generate final reports
python main.py reports --period 2024-08
```

### 4. Period Close
```bash
# Complete any remaining manual tasks
# Close the accounting period
python main.py run --period 2024-08 --auto
```

## 🎯 Best Practices

### Data Management
- **Regular Backups**: Schedule automated database backups
- **Data Validation**: Run validation checks before and after processing
- **Audit Trail**: Review all automated entries before finalizing

### Process Control
- **Staging Environment**: Test automation rules in a copy of production data
- **Incremental Processing**: Run components individually before full automation
- **Documentation**: Maintain records of custom rules and configurations

### Performance Optimization
- **Regular Maintenance**: Clean up old process execution records
- **Index Management**: Monitor database performance with large datasets
- **Batch Processing**: Use fiscal period filters for large transaction volumes

## 📚 Advanced Usage

### Custom Automation Rules

Add new automation rules via SQL:

```sql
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
);
```

### Custom Validation Rules

```sql
INSERT INTO validation_rules (
  rule_name, rule_type, validation_query,
  expected_result, tolerance_amount, severity
) VALUES (
  'Petty Cash Limit',
  'BALANCE_CHECK',
  'SELECT SUM(debit_amount) - SUM(credit_amount) FROM journal_entries j JOIN accounts a ON j.account_id = a.account_id WHERE a.account_code = "1050" AND t.fiscal_period = ?',
  '<=1000',
  0,
  'WARNING'
);
```

### Bulk Data Import

```python
from synthetic_data_generator import SyntheticDataGenerator

# Import from external system
generator = SyntheticDataGenerator()
# ... custom import logic
generator.close()
```

## 🤝 Contributing

This is a self-contained automation suite designed for educational and small business use. To extend functionality:

1. **Add new automation rules** in the database
2. **Create custom validation queries** for specific needs
3. **Extend report formats** in `report_generator.py`
4. **Add new checklist items** for your organization's process

## 📄 License

This project is provided as-is for educational and internal business use. Please ensure compliance with your organization's software policies and accounting standards.

## ⚡ Performance Notes

- **SQLite Performance**: Suitable for small to medium businesses (< 1M transactions)
- **Memory Usage**: Minimal memory footprint, processes data in batches
- **Processing Speed**: Complete month-end close typically takes < 5 minutes
- **Scalability**: For larger datasets, consider migrating to PostgreSQL or MySQL

## 🎉 Getting Started Checklist

- [ ] Download all Python files to a working directory
- [ ] Run `python main.py setup --sample-data` to initialize
- [ ] Review generated sample data with `python main.py reports --period 2024-08`
- [ ] Test automation with `python main.py run --period 2024-08 --auto`
- [ ] Customize configuration in `config.json`
- [ ] Add your organization's specific accounts and rules
- [ ] Run test suite with `python test_suite.py`
- [ ] Set up regular backup procedures
- [ ] Train your team on the CLI commands

---

**Ready to automate your month-end close?** Start with the setup command and explore the interactive mode to get familiar with all features!

```bash
python main.py setup --sample-data
python main.py interactive
```