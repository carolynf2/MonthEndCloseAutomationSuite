"""
Synthetic Data Generator for Month-End Close Automation Suite
Generates realistic accounting data for testing purposes
"""

import sqlite3
import random
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Tuple
import json


class SyntheticDataGenerator:
    def __init__(self, db_path: str = "accounting.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        
        # Initialize the database schema
        self._create_schema()
        
        # Chart of accounts template
        self.chart_of_accounts = [
            # Assets
            ("1000", "Cash - Operating", "ASSET", "CURRENT_ASSET", None, False),
            ("1010", "Cash - Savings", "ASSET", "CURRENT_ASSET", None, False),
            ("1100", "Accounts Receivable", "ASSET", "CURRENT_ASSET", None, False),
            ("1200", "Inventory", "ASSET", "CURRENT_ASSET", None, False),
            ("1300", "Prepaid Expenses", "ASSET", "CURRENT_ASSET", None, False),
            ("1500", "Equipment", "ASSET", "FIXED_ASSET", None, False),
            ("1510", "Accumulated Depreciation - Equipment", "ASSET", "FIXED_ASSET", None, False),
            ("1600", "Building", "ASSET", "FIXED_ASSET", None, False),
            ("1610", "Accumulated Depreciation - Building", "ASSET", "FIXED_ASSET", None, False),
            
            # Liabilities
            ("2000", "Accounts Payable", "LIABILITY", "CURRENT_LIABILITY", None, False),
            ("2100", "Accrued Expenses", "LIABILITY", "CURRENT_LIABILITY", None, False),
            ("2200", "Short-term Debt", "LIABILITY", "CURRENT_LIABILITY", None, False),
            ("2500", "Long-term Debt", "LIABILITY", "LONG_TERM_LIABILITY", None, False),
            
            # Equity
            ("3000", "Common Stock", "EQUITY", "CAPITAL", None, False),
            ("3100", "Retained Earnings", "EQUITY", "RETAINED_EARNINGS", None, False),
            ("3200", "Current Year Earnings", "EQUITY", "CURRENT_EARNINGS", None, False),
            
            # Revenue
            ("4000", "Sales Revenue", "REVENUE", "OPERATING_REVENUE", None, True),
            ("4100", "Service Revenue", "REVENUE", "OPERATING_REVENUE", None, True),
            ("4200", "Interest Income", "REVENUE", "NON_OPERATING_REVENUE", None, True),
            
            # Expenses
            ("5000", "Cost of Goods Sold", "EXPENSE", "OPERATING_EXPENSE", None, True),
            ("6000", "Salaries Expense", "EXPENSE", "OPERATING_EXPENSE", None, True),
            ("6100", "Rent Expense", "EXPENSE", "OPERATING_EXPENSE", None, True),
            ("6200", "Utilities Expense", "EXPENSE", "OPERATING_EXPENSE", None, True),
            ("6300", "Insurance Expense", "EXPENSE", "OPERATING_EXPENSE", None, True),
            ("6400", "Depreciation Expense", "EXPENSE", "OPERATING_EXPENSE", None, True),
            ("6500", "Office Supplies Expense", "EXPENSE", "OPERATING_EXPENSE", None, True),
            ("6600", "Professional Fees", "EXPENSE", "OPERATING_EXPENSE", None, True),
            ("6700", "Interest Expense", "EXPENSE", "NON_OPERATING_EXPENSE", None, True),
        ]
        
        # Transaction templates for realistic scenarios
        self.transaction_templates = [
            {"description": "Sales Invoice #{invoice_no}", "type": "SALES", "probability": 0.3},
            {"description": "Cash Receipt from Customer", "type": "CASH_RECEIPT", "probability": 0.2},
            {"description": "Vendor Invoice - {vendor}", "type": "VENDOR_BILL", "probability": 0.15},
            {"description": "Payroll Entry", "type": "PAYROLL", "probability": 0.1},
            {"description": "Bank Service Charges", "type": "BANK_CHARGE", "probability": 0.05},
            {"description": "Utility Payment", "type": "UTILITY", "probability": 0.05},
            {"description": "Rent Payment", "type": "RENT", "probability": 0.03},
            {"description": "Equipment Purchase", "type": "EQUIPMENT", "probability": 0.02},
            {"description": "Loan Payment", "type": "LOAN_PAYMENT", "probability": 0.03},
            {"description": "Insurance Payment", "type": "INSURANCE", "probability": 0.02},
            {"description": "Office Supplies Purchase", "type": "SUPPLIES", "probability": 0.05},
        ]
        
        self.vendors = ["ABC Supply Co", "Tech Solutions Inc", "Office Depot", "City Utilities", 
                       "Professional Services LLC", "Equipment Rental Co", "Insurance Corp"]
        
    def _create_schema(self):
        """Create database schema from SQL file"""
        with open("database_schema.sql", "r") as f:
            schema_sql = f.read()
        
        # Execute each statement separately
        statements = schema_sql.split(';')
        for statement in statements:
            if statement.strip():
                self.cursor.execute(statement)
        self.conn.commit()
    
    def generate_chart_of_accounts(self):
        """Generate the chart of accounts"""
        print("Generating chart of accounts...")
        
        for account_code, account_name, account_type, account_subtype, parent_id, requires_closing in self.chart_of_accounts:
            self.cursor.execute("""
                INSERT OR IGNORE INTO accounts 
                (account_code, account_name, account_type, account_subtype, parent_account_id, requires_closing)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (account_code, account_name, account_type, account_subtype, parent_id, requires_closing))
        
        self.conn.commit()
        print(f"Created {len(self.chart_of_accounts)} accounts")
    
    def generate_auto_journal_rules(self):
        """Generate automated journal entry rules"""
        print("Generating automated journal rules...")
        
        rules = [
            ("Monthly Depreciation - Equipment", "DEPRECIATION", "MONTHLY", "1500", "6400", "FIXED_AMOUNT", 500.00),
            ("Monthly Depreciation - Building", "DEPRECIATION", "MONTHLY", "1600", "6400", "FIXED_AMOUNT", 1200.00),
            ("Prepaid Insurance Amortization", "PREPAID", "MONTHLY", "1300", "6300", "PERCENTAGE", 8.33),
            ("Accrued Interest Expense", "ACCRUAL", "MONTHLY", "6700", "2100", "PERCENTAGE", 0.5),
        ]
        
        for rule_name, rule_type, frequency, source_code, target_code, calc_method, calc_value in rules:
            # Get account IDs
            source_id = self.cursor.execute("SELECT account_id FROM accounts WHERE account_code = ?", (source_code,)).fetchone()
            target_id = self.cursor.execute("SELECT account_id FROM accounts WHERE account_code = ?", (target_code,)).fetchone()
            
            if source_id and target_id:
                self.cursor.execute("""
                    INSERT OR IGNORE INTO auto_journal_rules 
                    (rule_name, rule_type, frequency, source_account_id, target_account_id, 
                     calculation_method, calculation_value, description_template)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (rule_name, rule_type, frequency, source_id[0], target_id[0], 
                     calc_method, calc_value, f"Auto: {rule_name}"))
        
        self.conn.commit()
        print(f"Created {len(rules)} automated journal rules")
    
    def generate_validation_rules(self):
        """Generate balance validation rules"""
        print("Generating validation rules...")
        
        rules = [
            ("Trial Balance", "BALANCE_CHECK", None, 
             "SELECT SUM(debit_amount) - SUM(credit_amount) FROM journal_entries j JOIN transactions t ON j.transaction_id = t.transaction_id WHERE t.fiscal_period = ?",
             "0", 0.01, 0, "ERROR"),
            ("Cash Balance Positive", "BALANCE_CHECK", ["1000", "1010"],
             "SELECT SUM(debit_amount) - SUM(credit_amount) FROM journal_entries j JOIN accounts a ON j.account_id = a.account_id JOIN transactions t ON j.transaction_id = t.transaction_id WHERE a.account_code IN ('1000', '1010') AND t.fiscal_period = ?",
             ">0", 0, 0, "WARNING"),
            ("AR Aging", "BALANCE_CHECK", ["1100"],
             "SELECT SUM(debit_amount) - SUM(credit_amount) FROM journal_entries j JOIN accounts a ON j.account_id = a.account_id JOIN transactions t ON j.transaction_id = t.transaction_id WHERE a.account_code = '1100' AND t.fiscal_period = ?",
             ">=0", 0, 0, "ERROR"),
        ]
        
        for rule_name, rule_type, account_codes, query, expected, tolerance_amt, tolerance_pct, severity in rules:
            account_ids_json = json.dumps(account_codes) if account_codes else None
            self.cursor.execute("""
                INSERT OR IGNORE INTO validation_rules 
                (rule_name, rule_type, account_ids, validation_query, expected_result, 
                 tolerance_amount, tolerance_percentage, severity, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (rule_name, rule_type, account_ids_json, query, expected, 
                 tolerance_amt, tolerance_pct, severity, f"Validates {rule_name}"))
        
        self.conn.commit()
        print(f"Created {len(rules)} validation rules")
    
    def generate_checklist_items(self):
        """Generate month-end checklist items"""
        print("Generating checklist items...")
        
        items = [
            ("Review Bank Reconciliations", "RECONCILIATION", "Review and approve all bank reconciliations", "Accounting Manager", None, 30, 1, False),
            ("Post Automated Journal Entries", "JOURNAL_ENTRIES", "Execute all automated journal entries", "System", None, 5, 2, True, "post_automated_entries"),
            ("Review Accruals", "ACCRUALS", "Review and post month-end accruals", "Senior Accountant", None, 45, 3, False),
            ("Depreciation Calculation", "DEPRECIATION", "Calculate and post depreciation entries", "System", None, 10, 4, True, "post_depreciation"),
            ("Trial Balance Review", "VALIDATION", "Review trial balance for accuracy", "Accounting Manager", [2, 3, 4], 20, 5, False),
            ("Financial Statement Preparation", "REPORTING", "Prepare preliminary financial statements", "Senior Accountant", [5], 60, 6, False),
            ("Balance Sheet Validation", "VALIDATION", "Validate balance sheet balances", "System", [6], 15, 7, True, "validate_balances"),
            ("Management Report Generation", "REPORTING", "Generate management reports", "System", [7], 20, 8, True, "generate_reports"),
            ("Final Review", "REVIEW", "Final review of all closing activities", "Controller", [8], 30, 9, False),
            ("Period Close", "CLOSING", "Close the accounting period", "Controller", [9], 5, 10, False),
        ]
        
        for item_name, category, description, assigned_to, depends_on, duration, sort_order, is_automated, *automation_func in items:
            depends_on_json = json.dumps(depends_on) if depends_on else None
            automation_function = automation_func[0] if automation_func else None
            
            self.cursor.execute("""
                INSERT OR IGNORE INTO checklist_items 
                (item_name, category, description, assigned_to, depends_on_items, 
                 estimated_duration, sort_order, is_automated, automation_function)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (item_name, category, description, assigned_to, depends_on_json, 
                 duration, sort_order, is_automated, automation_function))
        
        self.conn.commit()
        print(f"Created {len(items)} checklist items")
    
    def generate_transactions(self, start_date: datetime, end_date: datetime, num_transactions: int = 200):
        """Generate realistic transactions for a period"""
        print(f"Generating {num_transactions} transactions from {start_date.date()} to {end_date.date()}...")
        
        # Get account mappings
        accounts = self.cursor.execute("SELECT account_id, account_code, account_type FROM accounts").fetchall()
        account_map = {code: (id, type) for id, code, type in accounts}
        
        transaction_num = 1
        
        for _ in range(num_transactions):
            # Generate random transaction date
            days_diff = (end_date - start_date).days
            random_days = random.randint(0, days_diff)
            trans_date = start_date + timedelta(days=random_days)
            fiscal_period = trans_date.strftime("%Y-%m")
            
            # Select transaction type based on probability
            rand = random.random()
            cumulative_prob = 0
            selected_template = None
            
            for template in self.transaction_templates:
                cumulative_prob += template["probability"]
                if rand <= cumulative_prob:
                    selected_template = template
                    break
            
            if not selected_template:
                selected_template = self.transaction_templates[0]
            
            # Generate transaction based on type
            trans_data = self._generate_transaction_by_type(
                selected_template, trans_date, fiscal_period, transaction_num, account_map
            )
            
            if trans_data:
                trans_id = self._insert_transaction(trans_data, account_map)
                transaction_num += 1
        
        self.conn.commit()
        print(f"Generated {transaction_num - 1} transactions")
    
    def _generate_transaction_by_type(self, template: Dict, trans_date: datetime, 
                                    fiscal_period: str, trans_num: int, account_map: Dict) -> Dict:
        """Generate specific transaction based on type"""
        trans_type = template["type"]
        
        if trans_type == "SALES":
            invoice_no = f"INV-{trans_num:05d}"
            amount = Decimal(str(random.uniform(100, 5000))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            return {
                "number": f"SAL-{trans_num:05d}",
                "date": trans_date,
                "description": template["description"].format(invoice_no=invoice_no),
                "reference": invoice_no,
                "total_amount": amount,
                "fiscal_period": fiscal_period,
                "entries": [
                    {"account": "1100", "debit": amount, "credit": 0, "description": f"Sales to customer - {invoice_no}"},
                    {"account": "4000", "debit": 0, "credit": amount, "description": f"Sales revenue - {invoice_no}"},
                ]
            }
        
        elif trans_type == "CASH_RECEIPT":
            amount = Decimal(str(random.uniform(50, 3000))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            return {
                "number": f"CR-{trans_num:05d}",
                "date": trans_date,
                "description": template["description"],
                "reference": f"Receipt-{trans_num:05d}",
                "total_amount": amount,
                "fiscal_period": fiscal_period,
                "entries": [
                    {"account": "1000", "debit": amount, "credit": 0, "description": "Cash received from customer"},
                    {"account": "1100", "debit": 0, "credit": amount, "description": "Payment on account receivable"},
                ]
            }
        
        elif trans_type == "VENDOR_BILL":
            vendor = random.choice(self.vendors)
            amount = Decimal(str(random.uniform(100, 2000))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            expense_accounts = ["5000", "6100", "6200", "6500", "6600"]
            expense_account = random.choice(expense_accounts)
            
            return {
                "number": f"VB-{trans_num:05d}",
                "date": trans_date,
                "description": template["description"].format(vendor=vendor),
                "reference": f"Bill-{trans_num:05d}",
                "total_amount": amount,
                "fiscal_period": fiscal_period,
                "entries": [
                    {"account": expense_account, "debit": amount, "credit": 0, "description": f"Expense - {vendor}"},
                    {"account": "2000", "debit": 0, "credit": amount, "description": f"Amount owed to {vendor}"},
                ]
            }
        
        elif trans_type == "PAYROLL":
            gross_amount = Decimal(str(random.uniform(8000, 15000))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            net_amount = gross_amount * Decimal('0.75')  # Assume 25% deductions
            
            return {
                "number": f"PR-{trans_num:05d}",
                "date": trans_date,
                "description": template["description"],
                "reference": f"Payroll-{trans_date.strftime('%Y%m%d')}",
                "total_amount": gross_amount,
                "fiscal_period": fiscal_period,
                "entries": [
                    {"account": "6000", "debit": gross_amount, "credit": 0, "description": "Gross payroll expense"},
                    {"account": "1000", "debit": 0, "credit": net_amount, "description": "Net payroll paid"},
                    {"account": "2100", "debit": 0, "credit": gross_amount - net_amount, "description": "Payroll withholdings"},
                ]
            }
        
        # Add more transaction types as needed
        return None
    
    def _insert_transaction(self, trans_data: Dict, account_map: Dict) -> int:
        """Insert transaction and journal entries"""
        # Insert transaction
        self.cursor.execute("""
            INSERT INTO transactions 
            (transaction_number, transaction_date, description, reference, 
             total_amount, fiscal_period, is_posted, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (trans_data["number"], trans_data["date"], trans_data["description"],
             trans_data["reference"], trans_data["total_amount"], trans_data["fiscal_period"],
             True, "System"))
        
        trans_id = self.cursor.lastrowid
        
        # Insert journal entries
        for i, entry in enumerate(trans_data["entries"], 1):
            account_code = entry["account"]
            if account_code in account_map:
                account_id = account_map[account_code][0]
                self.cursor.execute("""
                    INSERT INTO journal_entries 
                    (transaction_id, account_id, debit_amount, credit_amount, description, line_number)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (trans_id, account_id, entry["debit"], entry["credit"], 
                     entry["description"], i))
        
        return trans_id
    
    def calculate_account_balances(self, fiscal_period: str):
        """Calculate and store account balances for the period"""
        print(f"Calculating account balances for {fiscal_period}...")
        
        self.cursor.execute("""
            INSERT OR REPLACE INTO account_balances 
            (account_id, fiscal_period, ending_balance, period_debits, period_credits)
            SELECT 
                a.account_id,
                ? as fiscal_period,
                CASE 
                    WHEN a.account_type IN ('ASSET', 'EXPENSE') THEN 
                        COALESCE(SUM(j.debit_amount) - SUM(j.credit_amount), 0)
                    ELSE 
                        COALESCE(SUM(j.credit_amount) - SUM(j.debit_amount), 0)
                END as ending_balance,
                COALESCE(SUM(j.debit_amount), 0) as period_debits,
                COALESCE(SUM(j.credit_amount), 0) as period_credits
            FROM accounts a
            LEFT JOIN journal_entries j ON a.account_id = j.account_id
            LEFT JOIN transactions t ON j.transaction_id = t.transaction_id 
                AND t.fiscal_period = ?
            GROUP BY a.account_id
        """, (fiscal_period, fiscal_period))
        
        self.conn.commit()
        print("Account balances calculated")
    
    def generate_sample_data(self, start_date: str = "2024-01-01", end_date: str = "2024-12-31"):
        """Generate complete sample dataset"""
        print("Generating complete sample dataset...")
        
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # Generate master data
        self.generate_chart_of_accounts()
        self.generate_auto_journal_rules()
        self.generate_validation_rules()
        self.generate_checklist_items()
        
        # Generate transactions
        self.generate_transactions(start_dt, end_dt, 500)
        
        # Calculate balances for each month
        current_date = start_dt
        while current_date <= end_dt:
            fiscal_period = current_date.strftime("%Y-%m")
            self.calculate_account_balances(fiscal_period)
            
            # Move to next month
            if current_date.month == 12:
                current_date = current_date.replace(year=current_date.year + 1, month=1)
            else:
                current_date = current_date.replace(month=current_date.month + 1)
        
        print("Sample data generation complete!")
    
    def close(self):
        """Close database connection"""
        self.conn.close()


if __name__ == "__main__":
    generator = SyntheticDataGenerator()
    try:
        generator.generate_sample_data()
        print("\nData generation summary:")
        print(f"- Database created: accounting.db")
        print(f"- Run 'python main.py' to start the month-end close automation")
    finally:
        generator.close()