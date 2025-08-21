"""
Journal Entry Automation Module
Handles automated journal entries for month-end close process
"""

import sqlite3
import json
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Tuple, Optional
import logging


class JournalAutomation:
    def __init__(self, db_path: str = "accounting.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        self.logger = logging.getLogger(__name__)
    
    def get_active_rules(self, frequency: str = "MONTHLY") -> List[Dict]:
        """Get all active automated journal rules for a given frequency"""
        self.cursor.execute("""
            SELECT r.rule_id, r.rule_name, r.rule_type, r.frequency,
                   r.source_account_id, r.target_account_id, r.calculation_method,
                   r.calculation_value, r.description_template,
                   sa.account_code as source_code, sa.account_name as source_name,
                   ta.account_code as target_code, ta.account_name as target_name
            FROM auto_journal_rules r
            JOIN accounts sa ON r.source_account_id = sa.account_id
            JOIN accounts ta ON r.target_account_id = ta.account_id
            WHERE r.is_active = TRUE AND r.frequency = ?
            ORDER BY r.rule_name
        """, (frequency,))
        
        rules = []
        for row in self.cursor.fetchall():
            rules.append({
                'rule_id': row[0],
                'rule_name': row[1],
                'rule_type': row[2],
                'frequency': row[3],
                'source_account_id': row[4],
                'target_account_id': row[5],
                'calculation_method': row[6],
                'calculation_value': row[7],
                'description_template': row[8],
                'source_code': row[9],
                'source_name': row[10],
                'target_code': row[11],
                'target_name': row[12]
            })
        
        return rules
    
    def calculate_journal_amount(self, rule: Dict, fiscal_period: str) -> Decimal:
        """Calculate the amount for a journal entry based on the rule"""
        calc_method = rule['calculation_method']
        calc_value = Decimal(str(rule['calculation_value']))
        
        if calc_method == "FIXED_AMOUNT":
            return calc_value
        
        elif calc_method == "PERCENTAGE":
            # Get the source account balance
            source_balance = self._get_account_balance(rule['source_account_id'], fiscal_period)
            return (source_balance * calc_value / 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        
        elif calc_method == "BALANCE_BASED":
            # Use the full balance of the source account
            return self._get_account_balance(rule['source_account_id'], fiscal_period)
        
        else:
            self.logger.warning(f"Unknown calculation method: {calc_method}")
            return Decimal('0.00')
    
    def _get_account_balance(self, account_id: int, fiscal_period: str) -> Decimal:
        """Get the current balance of an account for a fiscal period"""
        self.cursor.execute("""
            SELECT COALESCE(
                CASE 
                    WHEN a.account_type IN ('ASSET', 'EXPENSE') THEN 
                        SUM(j.debit_amount) - SUM(j.credit_amount)
                    ELSE 
                        SUM(j.credit_amount) - SUM(j.debit_amount)
                END, 0
            ) as balance
            FROM accounts a
            LEFT JOIN journal_entries j ON a.account_id = j.account_id
            LEFT JOIN transactions t ON j.transaction_id = t.transaction_id
            WHERE a.account_id = ? AND (t.fiscal_period IS NULL OR t.fiscal_period <= ?)
            GROUP BY a.account_id
        """, (account_id, fiscal_period))
        
        result = self.cursor.fetchone()
        return Decimal(str(result[0] if result else 0))
    
    def create_automated_journal_entry(self, rule: Dict, fiscal_period: str, 
                                     entry_date: datetime = None) -> Optional[int]:
        """Create an automated journal entry based on a rule"""
        if entry_date is None:
            entry_date = datetime.now()
        
        # Calculate the amount
        amount = self.calculate_journal_amount(rule, fiscal_period)
        
        if amount <= 0:
            self.logger.info(f"Skipping rule {rule['rule_name']} - calculated amount is {amount}")
            return None
        
        # Generate transaction number
        trans_number = self._generate_transaction_number("AUTO", entry_date)
        
        # Create description
        description = rule['description_template'] or f"Auto: {rule['rule_name']}"
        
        # Determine debit and credit accounts based on rule type
        entries = self._determine_journal_entries(rule, amount)
        
        try:
            # Insert transaction
            self.cursor.execute("""
                INSERT INTO transactions 
                (transaction_number, transaction_date, description, reference, 
                 total_amount, fiscal_period, is_posted, created_by, source_document)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (trans_number, entry_date, description, f"Rule-{rule['rule_id']}", 
                 amount, fiscal_period, True, "System", f"Auto Rule: {rule['rule_name']}"))
            
            trans_id = self.cursor.lastrowid
            
            # Insert journal entries
            for i, entry in enumerate(entries, 1):
                self.cursor.execute("""
                    INSERT INTO journal_entries 
                    (transaction_id, account_id, debit_amount, credit_amount, description, line_number)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (trans_id, entry['account_id'], entry['debit'], entry['credit'], 
                     entry['description'], i))
            
            self.conn.commit()
            self.logger.info(f"Created automated journal entry {trans_number} for rule {rule['rule_name']}, amount: ${amount}")
            return trans_id
        
        except Exception as e:
            self.conn.rollback()
            self.logger.error(f"Error creating automated journal entry for rule {rule['rule_name']}: {str(e)}")
            return None
    
    def _determine_journal_entries(self, rule: Dict, amount: Decimal) -> List[Dict]:
        """Determine the debit and credit entries based on rule type"""
        rule_type = rule['rule_type']
        entries = []
        
        if rule_type == "DEPRECIATION":
            # Debit: Depreciation Expense, Credit: Accumulated Depreciation
            entries = [
                {
                    'account_id': rule['target_account_id'],  # Expense account
                    'debit': amount,
                    'credit': Decimal('0.00'),
                    'description': f"Depreciation expense - {rule['rule_name']}"
                },
                {
                    'account_id': rule['source_account_id'],  # Asset account (but we need accum depreciation)
                    'debit': Decimal('0.00'),
                    'credit': amount,
                    'description': f"Accumulated depreciation - {rule['rule_name']}"
                }
            ]
        
        elif rule_type == "ACCRUAL":
            # Debit: Expense, Credit: Accrued Liability
            entries = [
                {
                    'account_id': rule['source_account_id'],  # Expense account
                    'debit': amount,
                    'credit': Decimal('0.00'),
                    'description': f"Accrued expense - {rule['rule_name']}"
                },
                {
                    'account_id': rule['target_account_id'],  # Liability account
                    'debit': Decimal('0.00'),
                    'credit': amount,
                    'description': f"Accrued liability - {rule['rule_name']}"
                }
            ]
        
        elif rule_type == "PREPAID":
            # Debit: Expense, Credit: Prepaid Asset
            entries = [
                {
                    'account_id': rule['target_account_id'],  # Expense account
                    'debit': amount,
                    'credit': Decimal('0.00'),
                    'description': f"Prepaid amortization - {rule['rule_name']}"
                },
                {
                    'account_id': rule['source_account_id'],  # Prepaid asset account
                    'debit': Decimal('0.00'),
                    'credit': amount,
                    'description': f"Prepaid reduction - {rule['rule_name']}"
                }
            ]
        
        elif rule_type == "CLOSING":
            # For closing entries, determine based on account types
            source_type = self._get_account_type(rule['source_account_id'])
            target_type = self._get_account_type(rule['target_account_id'])
            
            if source_type in ['REVENUE', 'EXPENSE']:
                # Close revenue/expense to retained earnings
                if source_type == 'REVENUE':
                    # Debit Revenue, Credit Retained Earnings
                    entries = [
                        {
                            'account_id': rule['source_account_id'],
                            'debit': amount,
                            'credit': Decimal('0.00'),
                            'description': f"Close revenue - {rule['rule_name']}"
                        },
                        {
                            'account_id': rule['target_account_id'],
                            'debit': Decimal('0.00'),
                            'credit': amount,
                            'description': f"To retained earnings - {rule['rule_name']}"
                        }
                    ]
                else:  # EXPENSE
                    # Debit Retained Earnings, Credit Expense
                    entries = [
                        {
                            'account_id': rule['target_account_id'],
                            'debit': amount,
                            'credit': Decimal('0.00'),
                            'description': f"From retained earnings - {rule['rule_name']}"
                        },
                        {
                            'account_id': rule['source_account_id'],
                            'debit': Decimal('0.00'),
                            'credit': amount,
                            'description': f"Close expense - {rule['rule_name']}"
                        }
                    ]
        
        else:
            # Default: Debit source, Credit target
            entries = [
                {
                    'account_id': rule['source_account_id'],
                    'debit': amount,
                    'credit': Decimal('0.00'),
                    'description': f"Auto entry - {rule['rule_name']}"
                },
                {
                    'account_id': rule['target_account_id'],
                    'debit': Decimal('0.00'),
                    'credit': amount,
                    'description': f"Auto entry - {rule['rule_name']}"
                }
            ]
        
        return entries
    
    def _get_account_type(self, account_id: int) -> str:
        """Get the account type for an account ID"""
        self.cursor.execute("SELECT account_type FROM accounts WHERE account_id = ?", (account_id,))
        result = self.cursor.fetchone()
        return result[0] if result else ""
    
    def _generate_transaction_number(self, prefix: str, trans_date: datetime) -> str:
        """Generate a unique transaction number"""
        date_str = trans_date.strftime("%Y%m%d")
        
        # Get the next sequence number for this date
        self.cursor.execute("""
            SELECT COUNT(*) + 1 FROM transactions 
            WHERE transaction_number LIKE ? AND DATE(transaction_date) = DATE(?)
        """, (f"{prefix}-{date_str}%", trans_date))
        
        seq_num = self.cursor.fetchone()[0]
        return f"{prefix}-{date_str}-{seq_num:03d}"
    
    def process_month_end_automation(self, fiscal_period: str, entry_date: datetime = None) -> Dict:
        """Process all automated journal entries for month-end"""
        if entry_date is None:
            entry_date = datetime.now()
        
        self.logger.info(f"Starting month-end automation for period {fiscal_period}")
        
        results = {
            'period': fiscal_period,
            'processed_rules': [],
            'successful_entries': 0,
            'failed_entries': 0,
            'total_amount': Decimal('0.00'),
            'errors': []
        }
        
        # Get all monthly automation rules
        rules = self.get_active_rules("MONTHLY")
        
        for rule in rules:
            try:
                trans_id = self.create_automated_journal_entry(rule, fiscal_period, entry_date)
                
                if trans_id:
                    amount = self.calculate_journal_amount(rule, fiscal_period)
                    results['successful_entries'] += 1
                    results['total_amount'] += amount
                    results['processed_rules'].append({
                        'rule_name': rule['rule_name'],
                        'transaction_id': trans_id,
                        'amount': float(amount),
                        'status': 'SUCCESS'
                    })
                else:
                    results['failed_entries'] += 1
                    results['processed_rules'].append({
                        'rule_name': rule['rule_name'],
                        'transaction_id': None,
                        'amount': 0,
                        'status': 'SKIPPED'
                    })
            
            except Exception as e:
                results['failed_entries'] += 1
                error_msg = f"Rule {rule['rule_name']}: {str(e)}"
                results['errors'].append(error_msg)
                results['processed_rules'].append({
                    'rule_name': rule['rule_name'],
                    'transaction_id': None,
                    'amount': 0,
                    'status': 'ERROR',
                    'error': str(e)
                })
                self.logger.error(error_msg)
        
        self.logger.info(f"Month-end automation complete. Successful: {results['successful_entries']}, Failed: {results['failed_entries']}")
        return results
    
    def create_closing_entries(self, fiscal_period: str, entry_date: datetime = None) -> Dict:
        """Create period closing entries for revenue and expense accounts"""
        if entry_date is None:
            entry_date = datetime.now()
        
        self.logger.info(f"Creating closing entries for period {fiscal_period}")
        
        results = {
            'period': fiscal_period,
            'revenue_entries': [],
            'expense_entries': [],
            'total_revenue': Decimal('0.00'),
            'total_expense': Decimal('0.00'),
            'net_income': Decimal('0.00'),
            'closing_transaction_id': None
        }
        
        # Get retained earnings account
        retained_earnings = self.cursor.execute("""
            SELECT account_id FROM accounts 
            WHERE account_type = 'EQUITY' AND account_subtype = 'RETAINED_EARNINGS'
            LIMIT 1
        """).fetchone()
        
        if not retained_earnings:
            results['error'] = "Retained earnings account not found"
            return results
        
        retained_earnings_id = retained_earnings[0]
        
        # Get revenue account balances
        revenue_accounts = self.cursor.execute("""
            SELECT a.account_id, a.account_code, a.account_name,
                   COALESCE(SUM(j.credit_amount) - SUM(j.debit_amount), 0) as balance
            FROM accounts a
            LEFT JOIN journal_entries j ON a.account_id = j.account_id
            LEFT JOIN transactions t ON j.transaction_id = t.transaction_id AND t.fiscal_period = ?
            WHERE a.account_type = 'REVENUE' AND a.requires_closing = TRUE
            GROUP BY a.account_id, a.account_code, a.account_name
            HAVING balance != 0
        """, (fiscal_period,)).fetchall()
        
        # Get expense account balances
        expense_accounts = self.cursor.execute("""
            SELECT a.account_id, a.account_code, a.account_name,
                   COALESCE(SUM(j.debit_amount) - SUM(j.credit_amount), 0) as balance
            FROM accounts a
            LEFT JOIN journal_entries j ON a.account_id = j.account_id
            LEFT JOIN transactions t ON j.transaction_id = t.transaction_id AND t.fiscal_period = ?
            WHERE a.account_type = 'EXPENSE' AND a.requires_closing = TRUE
            GROUP BY a.account_id, a.account_code, a.account_name
            HAVING balance != 0
        """, (fiscal_period,)).fetchall()
        
        # Create closing transaction
        trans_number = self._generate_transaction_number("CLOSE", entry_date)
        
        self.cursor.execute("""
            INSERT INTO transactions 
            (transaction_number, transaction_date, description, reference, 
             total_amount, fiscal_period, is_posted, is_closing_entry, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (trans_number, entry_date, f"Period closing entries - {fiscal_period}", 
             f"CLOSE-{fiscal_period}", 0, fiscal_period, True, True, "System"))
        
        trans_id = self.cursor.lastrowid
        results['closing_transaction_id'] = trans_id
        
        line_number = 1
        
        # Close revenue accounts
        for account_id, account_code, account_name, balance in revenue_accounts:
            balance_decimal = Decimal(str(balance))
            if balance_decimal > 0:
                # Debit revenue account to zero it out
                self.cursor.execute("""
                    INSERT INTO journal_entries 
                    (transaction_id, account_id, debit_amount, credit_amount, description, line_number)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (trans_id, account_id, balance_decimal, Decimal('0.00'), 
                     f"Close {account_name}", line_number))
                
                results['revenue_entries'].append({
                    'account_code': account_code,
                    'account_name': account_name,
                    'balance': float(balance_decimal)
                })
                results['total_revenue'] += balance_decimal
                line_number += 1
        
        # Close expense accounts
        for account_id, account_code, account_name, balance in expense_accounts:
            balance_decimal = Decimal(str(balance))
            if balance_decimal > 0:
                # Credit expense account to zero it out
                self.cursor.execute("""
                    INSERT INTO journal_entries 
                    (transaction_id, account_id, debit_amount, credit_amount, description, line_number)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (trans_id, account_id, Decimal('0.00'), balance_decimal, 
                     f"Close {account_name}", line_number))
                
                results['expense_entries'].append({
                    'account_code': account_code,
                    'account_name': account_name,
                    'balance': float(balance_decimal)
                })
                results['total_expense'] += balance_decimal
                line_number += 1
        
        # Calculate net income and close to retained earnings
        results['net_income'] = results['total_revenue'] - results['total_expense']
        
        if results['net_income'] != 0:
            if results['net_income'] > 0:
                # Credit retained earnings (profit)
                self.cursor.execute("""
                    INSERT INTO journal_entries 
                    (transaction_id, account_id, debit_amount, credit_amount, description, line_number)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (trans_id, retained_earnings_id, Decimal('0.00'), results['net_income'], 
                     "Net income to retained earnings", line_number))
            else:
                # Debit retained earnings (loss)
                self.cursor.execute("""
                    INSERT INTO journal_entries 
                    (transaction_id, account_id, debit_amount, credit_amount, description, line_number)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (trans_id, retained_earnings_id, abs(results['net_income']), Decimal('0.00'), 
                     "Net loss from retained earnings", line_number))
        
        # Update transaction total
        total_amount = results['total_revenue'] + results['total_expense']
        self.cursor.execute("""
            UPDATE transactions SET total_amount = ? WHERE transaction_id = ?
        """, (total_amount, trans_id))
        
        self.conn.commit()
        self.logger.info(f"Created closing entries. Net income: ${results['net_income']}")
        
        return results
    
    def close(self):
        """Close database connection"""
        self.conn.close()


if __name__ == "__main__":
    # Example usage
    automation = JournalAutomation()
    try:
        # Process month-end automation for current month
        current_period = datetime.now().strftime("%Y-%m")
        results = automation.process_month_end_automation(current_period)
        print(f"Processed {results['successful_entries']} automated entries")
        print(f"Total amount: ${results['total_amount']}")
    finally:
        automation.close()