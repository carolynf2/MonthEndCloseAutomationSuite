"""
Financial Report Generation Module
Generates standard financial reports for month-end close process
"""

import sqlite3
import json
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Tuple, Optional
import logging
from dataclasses import dataclass
import csv
import io


@dataclass
class ReportLine:
    account_code: str
    account_name: str
    balance: Decimal
    account_type: str
    account_subtype: str = ""
    line_number: int = 0
    

class ReportGenerator:
    def __init__(self, db_path: str = "accounting.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        self.logger = logging.getLogger(__name__)
    
    def generate_trial_balance(self, fiscal_period: str, include_zero_balances: bool = False) -> Dict:
        """Generate trial balance report"""
        self.logger.info(f"Generating trial balance for period {fiscal_period}")
        
        query = """
            SELECT 
                a.account_code,
                a.account_name,
                a.account_type,
                a.account_subtype,
                COALESCE(SUM(j.debit_amount), 0) as total_debits,
                COALESCE(SUM(j.credit_amount), 0) as total_credits,
                CASE 
                    WHEN a.account_type IN ('ASSET', 'EXPENSE') THEN 
                        COALESCE(SUM(j.debit_amount) - SUM(j.credit_amount), 0)
                    ELSE 
                        COALESCE(SUM(j.credit_amount) - SUM(j.debit_amount), 0)
                END as balance
            FROM accounts a
            LEFT JOIN journal_entries j ON a.account_id = j.account_id
            LEFT JOIN transactions t ON j.transaction_id = t.transaction_id 
                AND t.fiscal_period <= ? AND t.is_posted = TRUE
            WHERE a.is_active = TRUE
            GROUP BY a.account_id, a.account_code, a.account_name, a.account_type, a.account_subtype
        """
        
        if not include_zero_balances:
            query += " HAVING balance != 0"
        
        query += " ORDER BY a.account_code"
        
        self.cursor.execute(query, (fiscal_period,))
        results = self.cursor.fetchall()
        
        report_lines = []
        total_debits = Decimal('0.00')
        total_credits = Decimal('0.00')
        
        for row in results:
            account_code, account_name, account_type, account_subtype, debits, credits, balance = row
            
            balance_decimal = Decimal(str(balance))
            debits_decimal = Decimal(str(debits))
            credits_decimal = Decimal(str(credits))
            
            # For trial balance, show debits and credits separately
            debit_balance = balance_decimal if balance_decimal > 0 and account_type in ['ASSET', 'EXPENSE'] else Decimal('0.00')
            credit_balance = balance_decimal if balance_decimal > 0 and account_type in ['LIABILITY', 'EQUITY', 'REVENUE'] else Decimal('0.00')
            
            # Handle negative balances (contra accounts)
            if balance_decimal < 0:
                if account_type in ['ASSET', 'EXPENSE']:
                    credit_balance = abs(balance_decimal)
                    debit_balance = Decimal('0.00')
                else:
                    debit_balance = abs(balance_decimal)
                    credit_balance = Decimal('0.00')
            
            report_lines.append({
                'account_code': account_code,
                'account_name': account_name,
                'account_type': account_type,
                'account_subtype': account_subtype,
                'debit_balance': float(debit_balance),
                'credit_balance': float(credit_balance),
                'period_debits': float(debits_decimal),
                'period_credits': float(credits_decimal)
            })
            
            total_debits += debit_balance
            total_credits += credit_balance
        
        return {
            'report_type': 'Trial Balance',
            'fiscal_period': fiscal_period,
            'generated_date': datetime.now().isoformat(),
            'total_debits': float(total_debits),
            'total_credits': float(total_credits),
            'is_balanced': abs(total_debits - total_credits) < Decimal('0.01'),
            'difference': float(total_debits - total_credits),
            'lines': report_lines
        }
    
    def generate_balance_sheet(self, fiscal_period: str) -> Dict:
        """Generate balance sheet report"""
        self.logger.info(f"Generating balance sheet for period {fiscal_period}")
        
        # Get account balances for balance sheet accounts
        self.cursor.execute("""
            SELECT 
                a.account_code,
                a.account_name,
                a.account_type,
                a.account_subtype,
                CASE 
                    WHEN a.account_type IN ('ASSET', 'EXPENSE') THEN 
                        COALESCE(SUM(j.debit_amount) - SUM(j.credit_amount), 0)
                    ELSE 
                        COALESCE(SUM(j.credit_amount) - SUM(j.debit_amount), 0)
                END as balance
            FROM accounts a
            LEFT JOIN journal_entries j ON a.account_id = j.account_id
            LEFT JOIN transactions t ON j.transaction_id = t.transaction_id 
                AND t.fiscal_period <= ? AND t.is_posted = TRUE
            WHERE a.is_active = TRUE AND a.account_type IN ('ASSET', 'LIABILITY', 'EQUITY')
            GROUP BY a.account_id, a.account_code, a.account_name, a.account_type, a.account_subtype
            HAVING balance != 0
            ORDER BY a.account_type, a.account_subtype, a.account_code
        """, (fiscal_period,))
        
        results = self.cursor.fetchall()
        
        assets = {'current': [], 'fixed': [], 'other': []}
        liabilities = {'current': [], 'long_term': [], 'other': []}
        equity = []
        
        for row in results:
            account_code, account_name, account_type, account_subtype, balance = row
            balance_decimal = Decimal(str(balance))
            
            line_item = {
                'account_code': account_code,
                'account_name': account_name,
                'balance': float(balance_decimal)
            }
            
            if account_type == 'ASSET':
                if account_subtype == 'CURRENT_ASSET':
                    assets['current'].append(line_item)
                elif account_subtype == 'FIXED_ASSET':
                    assets['fixed'].append(line_item)
                else:
                    assets['other'].append(line_item)
            
            elif account_type == 'LIABILITY':
                if account_subtype == 'CURRENT_LIABILITY':
                    liabilities['current'].append(line_item)
                elif account_subtype == 'LONG_TERM_LIABILITY':
                    liabilities['long_term'].append(line_item)
                else:
                    liabilities['other'].append(line_item)
            
            elif account_type == 'EQUITY':
                equity.append(line_item)
        
        # Calculate totals
        total_current_assets = sum(item['balance'] for item in assets['current'])
        total_fixed_assets = sum(item['balance'] for item in assets['fixed'])
        total_other_assets = sum(item['balance'] for item in assets['other'])
        total_assets = total_current_assets + total_fixed_assets + total_other_assets
        
        total_current_liabilities = sum(item['balance'] for item in liabilities['current'])
        total_long_term_liabilities = sum(item['balance'] for item in liabilities['long_term'])
        total_other_liabilities = sum(item['balance'] for item in liabilities['other'])
        total_liabilities = total_current_liabilities + total_long_term_liabilities + total_other_liabilities
        
        total_equity = sum(item['balance'] for item in equity)
        total_liab_equity = total_liabilities + total_equity
        
        return {
            'report_type': 'Balance Sheet',
            'fiscal_period': fiscal_period,
            'generated_date': datetime.now().isoformat(),
            'assets': {
                'current_assets': {
                    'items': assets['current'],
                    'total': total_current_assets
                },
                'fixed_assets': {
                    'items': assets['fixed'],
                    'total': total_fixed_assets
                },
                'other_assets': {
                    'items': assets['other'],
                    'total': total_other_assets
                },
                'total_assets': total_assets
            },
            'liabilities': {
                'current_liabilities': {
                    'items': liabilities['current'],
                    'total': total_current_liabilities
                },
                'long_term_liabilities': {
                    'items': liabilities['long_term'],
                    'total': total_long_term_liabilities
                },
                'other_liabilities': {
                    'items': liabilities['other'],
                    'total': total_other_liabilities
                },
                'total_liabilities': total_liabilities
            },
            'equity': {
                'items': equity,
                'total_equity': total_equity
            },
            'total_liabilities_equity': total_liab_equity,
            'is_balanced': abs(total_assets - total_liab_equity) < 0.01
        }
    
    def generate_income_statement(self, fiscal_period: str, comparison_period: str = None) -> Dict:
        """Generate income statement (P&L) report"""
        self.logger.info(f"Generating income statement for period {fiscal_period}")
        
        def get_period_data(period):
            self.cursor.execute("""
                SELECT 
                    a.account_code,
                    a.account_name,
                    a.account_type,
                    a.account_subtype,
                    CASE 
                        WHEN a.account_type = 'REVENUE' THEN 
                            COALESCE(SUM(j.credit_amount) - SUM(j.debit_amount), 0)
                        WHEN a.account_type = 'EXPENSE' THEN 
                            COALESCE(SUM(j.debit_amount) - SUM(j.credit_amount), 0)
                        ELSE 0
                    END as balance
                FROM accounts a
                LEFT JOIN journal_entries j ON a.account_id = j.account_id
                LEFT JOIN transactions t ON j.transaction_id = t.transaction_id 
                    AND t.fiscal_period = ? AND t.is_posted = TRUE
                WHERE a.is_active = TRUE AND a.account_type IN ('REVENUE', 'EXPENSE')
                GROUP BY a.account_id, a.account_code, a.account_name, a.account_type, a.account_subtype
                HAVING balance != 0
                ORDER BY a.account_type DESC, a.account_subtype, a.account_code
            """, (period,))
            
            return self.cursor.fetchall()
        
        # Get current period data
        current_data = get_period_data(fiscal_period)
        
        revenue = {'operating': [], 'non_operating': [], 'other': []}
        expenses = {'operating': [], 'non_operating': [], 'other': []}
        
        for row in current_data:
            account_code, account_name, account_type, account_subtype, balance = row
            balance_decimal = Decimal(str(balance))
            
            line_item = {
                'account_code': account_code,
                'account_name': account_name,
                'current_period': float(balance_decimal)
            }
            
            # Add comparison period data if requested
            if comparison_period:
                comp_data = self.cursor.execute("""
                    SELECT CASE 
                        WHEN a.account_type = 'REVENUE' THEN 
                            COALESCE(SUM(j.credit_amount) - SUM(j.debit_amount), 0)
                        WHEN a.account_type = 'EXPENSE' THEN 
                            COALESCE(SUM(j.debit_amount) - SUM(j.credit_amount), 0)
                        ELSE 0
                    END as balance
                    FROM accounts a
                    LEFT JOIN journal_entries j ON a.account_id = j.account_id
                    LEFT JOIN transactions t ON j.transaction_id = t.transaction_id 
                        AND t.fiscal_period = ? AND t.is_posted = TRUE
                    WHERE a.account_code = ?
                """, (comparison_period, account_code)).fetchone()
                
                comp_balance = Decimal(str(comp_data[0] if comp_data else 0))
                line_item['comparison_period'] = float(comp_balance)
                line_item['variance'] = float(balance_decimal - comp_balance)
                line_item['variance_percent'] = float((balance_decimal - comp_balance) / comp_balance * 100) if comp_balance != 0 else 0
            
            if account_type == 'REVENUE':
                if account_subtype == 'OPERATING_REVENUE':
                    revenue['operating'].append(line_item)
                elif account_subtype == 'NON_OPERATING_REVENUE':
                    revenue['non_operating'].append(line_item)
                else:
                    revenue['other'].append(line_item)
            
            elif account_type == 'EXPENSE':
                if account_subtype == 'OPERATING_EXPENSE':
                    expenses['operating'].append(line_item)
                elif account_subtype == 'NON_OPERATING_EXPENSE':
                    expenses['non_operating'].append(line_item)
                else:
                    expenses['other'].append(line_item)
        
        # Calculate totals
        total_operating_revenue = sum(item['current_period'] for item in revenue['operating'])
        total_non_operating_revenue = sum(item['current_period'] for item in revenue['non_operating'])
        total_other_revenue = sum(item['current_period'] for item in revenue['other'])
        total_revenue = total_operating_revenue + total_non_operating_revenue + total_other_revenue
        
        total_operating_expenses = sum(item['current_period'] for item in expenses['operating'])
        total_non_operating_expenses = sum(item['current_period'] for item in expenses['non_operating'])
        total_other_expenses = sum(item['current_period'] for item in expenses['other'])
        total_expenses = total_operating_expenses + total_non_operating_expenses + total_other_expenses
        
        gross_profit = total_operating_revenue - total_operating_expenses
        net_income = total_revenue - total_expenses
        
        report = {
            'report_type': 'Income Statement',
            'fiscal_period': fiscal_period,
            'comparison_period': comparison_period,
            'generated_date': datetime.now().isoformat(),
            'revenue': {
                'operating_revenue': {
                    'items': revenue['operating'],
                    'total': total_operating_revenue
                },
                'non_operating_revenue': {
                    'items': revenue['non_operating'],
                    'total': total_non_operating_revenue
                },
                'other_revenue': {
                    'items': revenue['other'],
                    'total': total_other_revenue
                },
                'total_revenue': total_revenue
            },
            'expenses': {
                'operating_expenses': {
                    'items': expenses['operating'],
                    'total': total_operating_expenses
                },
                'non_operating_expenses': {
                    'items': expenses['non_operating'],
                    'total': total_non_operating_expenses
                },
                'other_expenses': {
                    'items': expenses['other'],
                    'total': total_other_expenses
                },
                'total_expenses': total_expenses
            },
            'gross_profit': gross_profit,
            'net_income': net_income
        }
        
        return report
    
    def generate_cash_flow_statement(self, fiscal_period: str) -> Dict:
        """Generate basic cash flow statement"""
        self.logger.info(f"Generating cash flow statement for period {fiscal_period}")
        
        # Get cash account balances
        self.cursor.execute("""
            SELECT 
                a.account_code,
                a.account_name,
                COALESCE(SUM(j.debit_amount) - SUM(j.credit_amount), 0) as period_change
            FROM accounts a
            LEFT JOIN journal_entries j ON a.account_id = j.account_id
            LEFT JOIN transactions t ON j.transaction_id = t.transaction_id 
                AND t.fiscal_period = ? AND t.is_posted = TRUE
            WHERE a.is_active = TRUE AND a.account_code LIKE '1%' 
                AND (LOWER(a.account_name) LIKE '%cash%' OR LOWER(a.account_name) LIKE '%bank%')
            GROUP BY a.account_id, a.account_code, a.account_name
            ORDER BY a.account_code
        """, (fiscal_period,))
        
        cash_accounts = []
        total_cash_change = Decimal('0.00')
        
        for row in self.cursor.fetchall():
            account_code, account_name, period_change = row
            change_decimal = Decimal(str(period_change))
            
            cash_accounts.append({
                'account_code': account_code,
                'account_name': account_name,
                'period_change': float(change_decimal)
            })
            
            total_cash_change += change_decimal
        
        # Simplified cash flow categorization
        # In a real implementation, this would analyze transaction types
        operating_activities = []
        investing_activities = []
        financing_activities = []
        
        # Get net income for operating activities starting point
        net_income_data = self.generate_income_statement(fiscal_period)
        net_income = net_income_data['net_income']
        
        operating_activities.append({
            'description': 'Net Income',
            'amount': net_income
        })
        
        return {
            'report_type': 'Cash Flow Statement',
            'fiscal_period': fiscal_period,
            'generated_date': datetime.now().isoformat(),
            'cash_accounts': cash_accounts,
            'operating_activities': {
                'items': operating_activities,
                'total': net_income  # Simplified
            },
            'investing_activities': {
                'items': investing_activities,
                'total': 0
            },
            'financing_activities': {
                'items': financing_activities,
                'total': 0
            },
            'net_change_in_cash': float(total_cash_change),
            'note': 'This is a simplified cash flow statement. Full implementation would require transaction categorization.'
        }
    
    def generate_general_ledger(self, fiscal_period: str, account_code: str = None) -> Dict:
        """Generate general ledger report for specific account or all accounts"""
        self.logger.info(f"Generating general ledger for period {fiscal_period}")
        
        query = """
            SELECT 
                t.transaction_date,
                t.transaction_number,
                t.description,
                t.reference,
                a.account_code,
                a.account_name,
                j.debit_amount,
                j.credit_amount,
                j.description as line_description
            FROM transactions t
            JOIN journal_entries j ON t.transaction_id = j.transaction_id
            JOIN accounts a ON j.account_id = a.account_id
            WHERE t.fiscal_period = ? AND t.is_posted = TRUE
        """
        
        params = [fiscal_period]
        
        if account_code:
            query += " AND a.account_code = ?"
            params.append(account_code)
        
        query += " ORDER BY a.account_code, t.transaction_date, t.transaction_number, j.line_number"
        
        self.cursor.execute(query, params)
        results = self.cursor.fetchall()
        
        # Group by account
        accounts = {}
        for row in results:
            trans_date, trans_number, description, reference, acc_code, acc_name, debit, credit, line_desc = row
            
            if acc_code not in accounts:
                accounts[acc_code] = {
                    'account_code': acc_code,
                    'account_name': acc_name,
                    'transactions': [],
                    'total_debits': 0,
                    'total_credits': 0,
                    'ending_balance': 0
                }
            
            debit_decimal = Decimal(str(debit or 0))
            credit_decimal = Decimal(str(credit or 0))
            
            accounts[acc_code]['transactions'].append({
                'date': trans_date,
                'transaction_number': trans_number,
                'description': description,
                'reference': reference,
                'line_description': line_desc,
                'debit': float(debit_decimal),
                'credit': float(credit_decimal)
            })
            
            accounts[acc_code]['total_debits'] += float(debit_decimal)
            accounts[acc_code]['total_credits'] += float(credit_decimal)
        
        # Calculate ending balances
        for acc_code in accounts:
            # Get account type to determine normal balance
            acc_type = self.cursor.execute(
                "SELECT account_type FROM accounts WHERE account_code = ?", 
                (acc_code,)
            ).fetchone()[0]
            
            if acc_type in ['ASSET', 'EXPENSE']:
                accounts[acc_code]['ending_balance'] = accounts[acc_code]['total_debits'] - accounts[acc_code]['total_credits']
            else:
                accounts[acc_code]['ending_balance'] = accounts[acc_code]['total_credits'] - accounts[acc_code]['total_debits']
        
        return {
            'report_type': 'General Ledger',
            'fiscal_period': fiscal_period,
            'account_filter': account_code,
            'generated_date': datetime.now().isoformat(),
            'accounts': list(accounts.values())
        }
    
    def export_report_to_csv(self, report_data: Dict, filename: str = None) -> str:
        """Export report data to CSV format"""
        if not filename:
            report_type = report_data.get('report_type', 'report').replace(' ', '_').lower()
            period = report_data.get('fiscal_period', 'unknown')
            filename = f"{report_type}_{period}.csv"
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([f"{report_data.get('report_type', 'Report')} - {report_data.get('fiscal_period', '')}"])
        writer.writerow([f"Generated: {report_data.get('generated_date', '')}"])
        writer.writerow([])  # Empty row
        
        # Handle different report types
        if report_data['report_type'] == 'Trial Balance':
            writer.writerow(['Account Code', 'Account Name', 'Account Type', 'Debit Balance', 'Credit Balance'])
            for line in report_data['lines']:
                writer.writerow([
                    line['account_code'],
                    line['account_name'],
                    line['account_type'],
                    line['debit_balance'] if line['debit_balance'] > 0 else '',
                    line['credit_balance'] if line['credit_balance'] > 0 else ''
                ])
            writer.writerow([])
            writer.writerow(['Total Debits:', report_data['total_debits']])
            writer.writerow(['Total Credits:', report_data['total_credits']])
            writer.writerow(['Difference:', report_data['difference']])
        
        elif report_data['report_type'] == 'Balance Sheet':
            # Assets
            writer.writerow(['ASSETS'])
            writer.writerow(['Current Assets'])
            for item in report_data['assets']['current_assets']['items']:
                writer.writerow(['', item['account_name'], item['balance']])
            writer.writerow(['', 'Total Current Assets', report_data['assets']['current_assets']['total']])
            writer.writerow([])
            
            writer.writerow(['Fixed Assets'])
            for item in report_data['assets']['fixed_assets']['items']:
                writer.writerow(['', item['account_name'], item['balance']])
            writer.writerow(['', 'Total Fixed Assets', report_data['assets']['fixed_assets']['total']])
            writer.writerow([])
            
            writer.writerow(['TOTAL ASSETS', '', report_data['assets']['total_assets']])
            writer.writerow([])
            
            # Liabilities and Equity
            writer.writerow(['LIABILITIES'])
            writer.writerow(['Current Liabilities'])
            for item in report_data['liabilities']['current_liabilities']['items']:
                writer.writerow(['', item['account_name'], item['balance']])
            writer.writerow(['', 'Total Current Liabilities', report_data['liabilities']['current_liabilities']['total']])
            writer.writerow([])
            
            writer.writerow(['EQUITY'])
            for item in report_data['equity']['items']:
                writer.writerow(['', item['account_name'], item['balance']])
            writer.writerow(['', 'Total Equity', report_data['equity']['total_equity']])
            writer.writerow([])
            
            writer.writerow(['TOTAL LIABILITIES & EQUITY', '', report_data['total_liabilities_equity']])
        
        # Add more report type handling as needed
        
        csv_content = output.getvalue()
        output.close()
        
        # Save to file
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            f.write(csv_content)
        
        return filename
    
    def close(self):
        """Close database connection"""
        self.conn.close()


if __name__ == "__main__":
    # Example usage
    generator = ReportGenerator()
    try:
        current_period = datetime.now().strftime("%Y-%m")
        
        # Generate trial balance
        trial_balance = generator.generate_trial_balance(current_period)
        print(f"Trial Balance for {current_period}")
        print(f"Total Debits: ${trial_balance['total_debits']}")
        print(f"Total Credits: ${trial_balance['total_credits']}")
        print(f"Balanced: {trial_balance['is_balanced']}")
        
        # Export to CSV
        csv_file = generator.export_report_to_csv(trial_balance)
        print(f"Exported to: {csv_file}")
        
    finally:
        generator.close()