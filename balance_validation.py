"""
Balance Validation System
Validates account balances and financial data integrity
"""

import sqlite3
import json
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Tuple, Optional, Any
import logging
import re


class BalanceValidator:
    def __init__(self, db_path: str = "accounting.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        self.logger = logging.getLogger(__name__)
    
    def validate_trial_balance(self, fiscal_period: str) -> Dict:
        """Validate that debits equal credits for the period"""
        self.logger.info(f"Validating trial balance for period {fiscal_period}")
        
        self.cursor.execute("""
            SELECT 
                SUM(j.debit_amount) as total_debits,
                SUM(j.credit_amount) as total_credits,
                SUM(j.debit_amount) - SUM(j.credit_amount) as difference
            FROM journal_entries j
            JOIN transactions t ON j.transaction_id = t.transaction_id
            WHERE t.fiscal_period = ? AND t.is_posted = TRUE
        """, (fiscal_period,))
        
        result = self.cursor.fetchone()
        total_debits = Decimal(str(result[0] or 0))
        total_credits = Decimal(str(result[1] or 0))
        difference = Decimal(str(result[2] or 0))
        
        is_balanced = abs(difference) < Decimal('0.01')  # Allow for small rounding differences
        
        return {
            'period': fiscal_period,
            'total_debits': float(total_debits),
            'total_credits': float(total_credits),
            'difference': float(difference),
            'is_balanced': is_balanced,
            'status': 'PASS' if is_balanced else 'FAIL',
            'message': 'Trial balance is in balance' if is_balanced else f'Trial balance is out of balance by ${abs(difference)}'
        }
    
    def validate_account_balances(self, fiscal_period: str) -> Dict:
        """Validate individual account balances"""
        self.logger.info(f"Validating account balances for period {fiscal_period}")
        
        results = {
            'period': fiscal_period,
            'account_validations': [],
            'total_accounts': 0,
            'passed_accounts': 0,
            'failed_accounts': 0,
            'warnings': []
        }
        
        # Get all accounts with activity in the period
        self.cursor.execute("""
            SELECT DISTINCT a.account_id, a.account_code, a.account_name, a.account_type
            FROM accounts a
            JOIN journal_entries j ON a.account_id = j.account_id
            JOIN transactions t ON j.transaction_id = t.transaction_id
            WHERE t.fiscal_period = ? AND t.is_posted = TRUE
            ORDER BY a.account_code
        """, (fiscal_period,))
        
        accounts = self.cursor.fetchall()
        results['total_accounts'] = len(accounts)
        
        for account_id, account_code, account_name, account_type in accounts:
            validation = self._validate_single_account(account_id, account_code, account_name, 
                                                     account_type, fiscal_period)
            results['account_validations'].append(validation)
            
            if validation['status'] == 'PASS':
                results['passed_accounts'] += 1
            elif validation['status'] == 'FAIL':
                results['failed_accounts'] += 1
            elif validation['status'] == 'WARNING':
                results['warnings'].append(validation)
        
        return results
    
    def _validate_single_account(self, account_id: int, account_code: str, 
                                account_name: str, account_type: str, fiscal_period: str) -> Dict:
        """Validate a single account balance"""
        # Calculate account balance
        self.cursor.execute("""
            SELECT 
                SUM(j.debit_amount) as total_debits,
                SUM(j.credit_amount) as total_credits
            FROM journal_entries j
            JOIN transactions t ON j.transaction_id = t.transaction_id
            WHERE j.account_id = ? AND t.fiscal_period <= ? AND t.is_posted = TRUE
        """, (account_id, fiscal_period))
        
        result = self.cursor.fetchone()
        total_debits = Decimal(str(result[0] or 0))
        total_credits = Decimal(str(result[1] or 0))
        
        # Calculate balance based on account type
        if account_type in ['ASSET', 'EXPENSE']:
            balance = total_debits - total_credits
            normal_balance_side = 'DEBIT'
        else:  # LIABILITY, EQUITY, REVENUE
            balance = total_credits - total_debits
            normal_balance_side = 'CREDIT'
        
        validation = {
            'account_id': account_id,
            'account_code': account_code,
            'account_name': account_name,
            'account_type': account_type,
            'balance': float(balance),
            'total_debits': float(total_debits),
            'total_credits': float(total_credits),
            'normal_balance_side': normal_balance_side,
            'status': 'PASS',
            'issues': []
        }
        
        # Validate based on account type
        if account_type == 'ASSET':
            if balance < 0:
                validation['status'] = 'WARNING'
                validation['issues'].append(f"Asset account has negative balance: ${balance}")
        
        elif account_type == 'LIABILITY':
            if balance < 0:
                validation['status'] = 'WARNING'
                validation['issues'].append(f"Liability account has negative balance: ${balance}")
        
        elif account_type == 'EQUITY':
            # Equity can be negative (retained earnings deficit)
            pass
        
        elif account_type == 'REVENUE':
            if balance < 0:
                validation['status'] = 'WARNING'
                validation['issues'].append(f"Revenue account has negative balance: ${balance}")
        
        elif account_type == 'EXPENSE':
            if balance < 0:
                validation['status'] = 'WARNING'
                validation['issues'].append(f"Expense account has negative balance: ${balance}")
        
        # Check for unusually large balances
        if abs(balance) > 1000000:  # $1M threshold
            validation['status'] = 'WARNING'
            validation['issues'].append(f"Account balance is unusually large: ${balance}")
        
        return validation
    
    def run_custom_validation_rules(self, fiscal_period: str) -> Dict:
        """Run custom validation rules defined in the database"""
        self.logger.info(f"Running custom validation rules for period {fiscal_period}")
        
        # Get active validation rules
        self.cursor.execute("""
            SELECT rule_id, rule_name, rule_type, account_ids, validation_query,
                   expected_result, tolerance_amount, tolerance_percentage, severity, description
            FROM validation_rules
            WHERE is_active = TRUE
            ORDER BY severity DESC, rule_name
        """)
        
        rules = self.cursor.fetchall()
        
        results = {
            'period': fiscal_period,
            'rule_results': [],
            'total_rules': len(rules),
            'passed_rules': 0,
            'failed_rules': 0,
            'warning_rules': 0
        }
        
        for rule in rules:
            rule_id, rule_name, rule_type, account_ids_json, validation_query, expected_result, tolerance_amount, tolerance_percentage, severity, description = rule
            
            rule_result = self._execute_validation_rule(
                rule_id, rule_name, rule_type, validation_query, expected_result,
                tolerance_amount, tolerance_percentage, severity, fiscal_period
            )
            
            results['rule_results'].append(rule_result)
            
            if rule_result['status'] == 'PASS':
                results['passed_rules'] += 1
            elif rule_result['status'] == 'FAIL':
                results['failed_rules'] += 1
            elif rule_result['status'] == 'WARNING':
                results['warning_rules'] += 1
        
        return results
    
    def _execute_validation_rule(self, rule_id: int, rule_name: str, rule_type: str,
                                validation_query: str, expected_result: str,
                                tolerance_amount: float, tolerance_percentage: float,
                                severity: str, fiscal_period: str) -> Dict:
        """Execute a single validation rule"""
        rule_result = {
            'rule_id': rule_id,
            'rule_name': rule_name,
            'rule_type': rule_type,
            'severity': severity,
            'status': 'PASS',
            'actual_result': None,
            'expected_result': expected_result,
            'difference': None,
            'message': '',
            'error': None
        }
        
        try:
            # Execute the validation query
            self.cursor.execute(validation_query, (fiscal_period,))
            result = self.cursor.fetchone()
            
            if result is None:
                rule_result['status'] = 'FAIL'
                rule_result['message'] = 'Query returned no results'
                return rule_result
            
            actual_value = result[0]
            rule_result['actual_result'] = actual_value
            
            # Parse expected result
            if expected_result.startswith('>'):
                expected_threshold = float(expected_result[1:])
                if actual_value <= expected_threshold:
                    rule_result['status'] = 'FAIL'
                    rule_result['message'] = f'Value {actual_value} is not greater than {expected_threshold}'
            
            elif expected_result.startswith('<'):
                expected_threshold = float(expected_result[1:])
                if actual_value >= expected_threshold:
                    rule_result['status'] = 'FAIL'
                    rule_result['message'] = f'Value {actual_value} is not less than {expected_threshold}'
            
            elif expected_result.startswith('>='):
                expected_threshold = float(expected_result[2:])
                if actual_value < expected_threshold:
                    rule_result['status'] = 'FAIL'
                    rule_result['message'] = f'Value {actual_value} is not greater than or equal to {expected_threshold}'
            
            elif expected_result.startswith('<='):
                expected_threshold = float(expected_result[2:])
                if actual_value > expected_threshold:
                    rule_result['status'] = 'FAIL'
                    rule_result['message'] = f'Value {actual_value} is not less than or equal to {expected_threshold}'
            
            else:
                # Exact match with tolerance
                try:
                    expected_value = float(expected_result)
                    difference = abs(actual_value - expected_value)
                    rule_result['difference'] = difference
                    
                    # Check against tolerances
                    tolerance_failed = False
                    
                    if tolerance_amount > 0 and difference > tolerance_amount:
                        tolerance_failed = True
                    
                    if tolerance_percentage > 0 and expected_value != 0:
                        percentage_diff = (difference / abs(expected_value)) * 100
                        if percentage_diff > tolerance_percentage:
                            tolerance_failed = True
                    
                    if tolerance_failed:
                        rule_result['status'] = 'FAIL'
                        rule_result['message'] = f'Value {actual_value} differs from expected {expected_value} by {difference}'
                    
                except ValueError:
                    # String comparison
                    if str(actual_value) != expected_result:
                        rule_result['status'] = 'FAIL'
                        rule_result['message'] = f'Value "{actual_value}" does not match expected "{expected_result}"'
            
            if rule_result['status'] == 'PASS':
                rule_result['message'] = f'Validation passed: {actual_value}'
            
            # Adjust status based on severity for warnings
            if rule_result['status'] == 'FAIL' and severity == 'WARNING':
                rule_result['status'] = 'WARNING'
        
        except Exception as e:
            rule_result['status'] = 'FAIL'
            rule_result['error'] = str(e)
            rule_result['message'] = f'Error executing validation rule: {str(e)}'
            self.logger.error(f"Error in validation rule {rule_name}: {str(e)}")
        
        return rule_result
    
    def validate_financial_ratios(self, fiscal_period: str) -> Dict:
        """Validate key financial ratios"""
        self.logger.info(f"Validating financial ratios for period {fiscal_period}")
        
        results = {
            'period': fiscal_period,
            'ratios': {},
            'status': 'PASS',
            'warnings': []
        }
        
        # Current Ratio (Current Assets / Current Liabilities)
        current_assets = self._get_account_type_balance('ASSET', 'CURRENT_ASSET', fiscal_period)
        current_liabilities = self._get_account_type_balance('LIABILITY', 'CURRENT_LIABILITY', fiscal_period)
        
        if current_liabilities > 0:
            current_ratio = current_assets / current_liabilities
            results['ratios']['current_ratio'] = float(current_ratio)
            
            if current_ratio < 1.0:
                results['warnings'].append(f'Current ratio is low: {current_ratio:.2f} (current assets may not cover current liabilities)')
        else:
            results['ratios']['current_ratio'] = None
            results['warnings'].append('Cannot calculate current ratio: no current liabilities')
        
        # Debt to Equity Ratio
        total_debt = self._get_account_type_balance('LIABILITY', None, fiscal_period)
        total_equity = self._get_account_type_balance('EQUITY', None, fiscal_period)
        
        if total_equity > 0:
            debt_to_equity = total_debt / total_equity
            results['ratios']['debt_to_equity'] = float(debt_to_equity)
            
            if debt_to_equity > 2.0:
                results['warnings'].append(f'Debt to equity ratio is high: {debt_to_equity:.2f}')
        else:
            results['ratios']['debt_to_equity'] = None
            if total_equity < 0:
                results['warnings'].append('Negative equity detected')
        
        # Asset Coverage (Total Assets should equal Total Liabilities + Equity)
        total_assets = self._get_account_type_balance('ASSET', None, fiscal_period)
        total_liab_equity = total_debt + total_equity
        
        balance_difference = abs(total_assets - total_liab_equity)
        results['ratios']['balance_sheet_difference'] = float(balance_difference)
        
        if balance_difference > 0.01:
            results['status'] = 'FAIL'
            results['warnings'].append(f'Balance sheet does not balance: difference of ${balance_difference}')
        
        return results
    
    def _get_account_type_balance(self, account_type: str, account_subtype: Optional[str], fiscal_period: str) -> Decimal:
        """Get the total balance for accounts of a specific type"""
        query = """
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
            WHERE a.account_type = ? 
        """
        
        params = [account_type]
        
        if account_subtype:
            query += " AND a.account_subtype = ?"
            params.append(account_subtype)
        
        query += " AND (t.fiscal_period IS NULL OR t.fiscal_period <= ?) AND (t.is_posted IS NULL OR t.is_posted = TRUE)"
        params.append(fiscal_period)
        
        self.cursor.execute(query, params)
        result = self.cursor.fetchone()
        return Decimal(str(result[0] if result else 0))
    
    def generate_validation_report(self, fiscal_period: str) -> Dict:
        """Generate a comprehensive validation report"""
        self.logger.info(f"Generating validation report for period {fiscal_period}")
        
        report = {
            'period': fiscal_period,
            'generated_date': datetime.now().isoformat(),
            'overall_status': 'PASS',
            'summary': {
                'total_validations': 0,
                'passed_validations': 0,
                'failed_validations': 0,
                'warnings': 0
            },
            'validations': {}
        }
        
        # Trial Balance Validation
        trial_balance = self.validate_trial_balance(fiscal_period)
        report['validations']['trial_balance'] = trial_balance
        report['summary']['total_validations'] += 1
        
        if trial_balance['status'] == 'PASS':
            report['summary']['passed_validations'] += 1
        else:
            report['summary']['failed_validations'] += 1
            report['overall_status'] = 'FAIL'
        
        # Account Balance Validation
        account_balances = self.validate_account_balances(fiscal_period)
        report['validations']['account_balances'] = account_balances
        report['summary']['total_validations'] += account_balances['total_accounts']
        report['summary']['passed_validations'] += account_balances['passed_accounts']
        report['summary']['failed_validations'] += account_balances['failed_accounts']
        report['summary']['warnings'] += len(account_balances['warnings'])
        
        if account_balances['failed_accounts'] > 0:
            report['overall_status'] = 'FAIL'
        
        # Custom Validation Rules
        custom_rules = self.run_custom_validation_rules(fiscal_period)
        report['validations']['custom_rules'] = custom_rules
        report['summary']['total_validations'] += custom_rules['total_rules']
        report['summary']['passed_validations'] += custom_rules['passed_rules']
        report['summary']['failed_validations'] += custom_rules['failed_rules']
        report['summary']['warnings'] += custom_rules['warning_rules']
        
        if custom_rules['failed_rules'] > 0:
            report['overall_status'] = 'FAIL'
        
        # Financial Ratios
        ratios = self.validate_financial_ratios(fiscal_period)
        report['validations']['financial_ratios'] = ratios
        report['summary']['total_validations'] += 1
        
        if ratios['status'] == 'PASS':
            report['summary']['passed_validations'] += 1
        else:
            report['summary']['failed_validations'] += 1
            report['overall_status'] = 'FAIL'
        
        report['summary']['warnings'] += len(ratios['warnings'])
        
        return report
    
    def close(self):
        """Close database connection"""
        self.conn.close()


if __name__ == "__main__":
    # Example usage
    validator = BalanceValidator()
    try:
        current_period = datetime.now().strftime("%Y-%m")
        report = validator.generate_validation_report(current_period)
        print(f"Validation report for {current_period}:")
        print(f"Overall status: {report['overall_status']}")
        print(f"Passed: {report['summary']['passed_validations']}")
        print(f"Failed: {report['summary']['failed_validations']}")
        print(f"Warnings: {report['summary']['warnings']}")
    finally:
        validator.close()