"""
Comprehensive Test Suite for Month-End Close Automation Suite
Tests all components with synthetic data
"""

import unittest
import tempfile
import os
import shutil
import sqlite3
from datetime import datetime, timedelta
from decimal import Decimal
import json
import logging

# Import all modules to test
from synthetic_data_generator import SyntheticDataGenerator
from journal_automation import JournalAutomation
from balance_validation import BalanceValidator
from report_generator import ReportGenerator
from checklist_manager import ChecklistManager
from main import MonthEndAutomation


class TestSyntheticDataGenerator(unittest.TestCase):
    """Test synthetic data generation"""
    
    def setUp(self):
        self.test_db = tempfile.mktemp(suffix='.db')
        self.generator = SyntheticDataGenerator(self.test_db)
    
    def tearDown(self):
        self.generator.close()
        if os.path.exists(self.test_db):
            os.remove(self.test_db)
    
    def test_database_schema_creation(self):
        """Test database schema is created correctly"""
        conn = sqlite3.connect(self.test_db)
        cursor = conn.cursor()
        
        # Check if all tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        
        expected_tables = [
            'accounts', 'transactions', 'journal_entries', 'auto_journal_rules',
            'validation_rules', 'checklist_items', 'process_execution',
            'checklist_execution', 'account_balances'
        ]
        
        for table in expected_tables:
            self.assertIn(table, tables, f"Table {table} not created")
        
        conn.close()
    
    def test_chart_of_accounts_generation(self):
        """Test chart of accounts is generated correctly"""
        self.generator.generate_chart_of_accounts()
        
        conn = sqlite3.connect(self.test_db)
        cursor = conn.cursor()
        
        # Check account count
        cursor.execute("SELECT COUNT(*) FROM accounts")
        account_count = cursor.fetchone()[0]
        self.assertGreater(account_count, 20, "Should create multiple accounts")
        
        # Check account types
        cursor.execute("SELECT DISTINCT account_type FROM accounts")
        account_types = [row[0] for row in cursor.fetchall()]
        
        expected_types = ['ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE']
        for account_type in expected_types:
            self.assertIn(account_type, account_types, f"Missing account type: {account_type}")
        
        conn.close()
    
    def test_transaction_generation(self):
        """Test transaction generation creates valid data"""
        self.generator.generate_chart_of_accounts()
        
        start_date = datetime(2024, 1, 1)
        end_date = datetime(2024, 1, 31)
        self.generator.generate_transactions(start_date, end_date, 50)
        
        conn = sqlite3.connect(self.test_db)
        cursor = conn.cursor()
        
        # Check transaction count
        cursor.execute("SELECT COUNT(*) FROM transactions")
        transaction_count = cursor.fetchone()[0]
        self.assertGreater(transaction_count, 0, "Should create transactions")
        
        # Check journal entries balance
        cursor.execute("SELECT SUM(debit_amount), SUM(credit_amount) FROM journal_entries")
        total_debits, total_credits = cursor.fetchone()
        self.assertEqual(total_debits, total_credits, "Debits should equal credits")
        
        conn.close()
    
    def test_sample_data_generation(self):
        """Test complete sample data generation"""
        self.generator.generate_sample_data("2024-01-01", "2024-01-31")
        
        conn = sqlite3.connect(self.test_db)
        cursor = conn.cursor()
        
        # Check all data types exist
        cursor.execute("SELECT COUNT(*) FROM accounts")
        self.assertGreater(cursor.fetchone()[0], 0)
        
        cursor.execute("SELECT COUNT(*) FROM transactions")
        self.assertGreater(cursor.fetchone()[0], 0)
        
        cursor.execute("SELECT COUNT(*) FROM auto_journal_rules")
        self.assertGreater(cursor.fetchone()[0], 0)
        
        cursor.execute("SELECT COUNT(*) FROM checklist_items")
        self.assertGreater(cursor.fetchone()[0], 0)
        
        conn.close()


class TestJournalAutomation(unittest.TestCase):
    """Test journal entry automation"""
    
    def setUp(self):
        self.test_db = tempfile.mktemp(suffix='.db')
        self.generator = SyntheticDataGenerator(self.test_db)
        self.generator.generate_sample_data("2024-01-01", "2024-01-31")
        self.generator.close()
        
        self.automation = JournalAutomation(self.test_db)
    
    def tearDown(self):
        self.automation.close()
        if os.path.exists(self.test_db):
            os.remove(self.test_db)
    
    def test_get_active_rules(self):
        """Test retrieval of active automation rules"""
        rules = self.automation.get_active_rules("MONTHLY")
        self.assertGreater(len(rules), 0, "Should have active rules")
        
        for rule in rules:
            self.assertIn('rule_name', rule)
            self.assertIn('rule_type', rule)
            self.assertEqual(rule['frequency'], 'MONTHLY')
    
    def test_automated_journal_creation(self):
        """Test creation of automated journal entries"""
        fiscal_period = "2024-01"
        results = self.automation.process_month_end_automation(fiscal_period)
        
        self.assertIn('successful_entries', results)
        self.assertIn('failed_entries', results)
        self.assertIn('total_amount', results)
        
        # Check that entries were created
        if results['successful_entries'] > 0:
            conn = sqlite3.connect(self.test_db)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT COUNT(*) FROM transactions 
                WHERE created_by = 'System' AND fiscal_period = ?
            """, (fiscal_period,))
            
            auto_transactions = cursor.fetchone()[0]
            self.assertGreater(auto_transactions, 0, "Should create automated transactions")
            conn.close()
    
    def test_closing_entries_creation(self):
        """Test period closing entries"""
        fiscal_period = "2024-01"
        results = self.automation.create_closing_entries(fiscal_period)
        
        self.assertIn('revenue_entries', results)
        self.assertIn('expense_entries', results)
        self.assertIn('net_income', results)
        self.assertIn('closing_transaction_id', results)
        
        if results['closing_transaction_id']:
            conn = sqlite3.connect(self.test_db)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT COUNT(*) FROM transactions 
                WHERE transaction_id = ? AND is_closing_entry = TRUE
            """, (results['closing_transaction_id'],))
            
            closing_count = cursor.fetchone()[0]
            self.assertEqual(closing_count, 1, "Should create one closing transaction")
            conn.close()


class TestBalanceValidation(unittest.TestCase):
    """Test balance validation system"""
    
    def setUp(self):
        self.test_db = tempfile.mktemp(suffix='.db')
        self.generator = SyntheticDataGenerator(self.test_db)
        self.generator.generate_sample_data("2024-01-01", "2024-01-31")
        self.generator.close()
        
        self.validator = BalanceValidator(self.test_db)
    
    def tearDown(self):
        self.validator.close()
        if os.path.exists(self.test_db):
            os.remove(self.test_db)
    
    def test_trial_balance_validation(self):
        """Test trial balance validation"""
        fiscal_period = "2024-01"
        result = self.validator.validate_trial_balance(fiscal_period)
        
        self.assertIn('total_debits', result)
        self.assertIn('total_credits', result)
        self.assertIn('is_balanced', result)
        self.assertIn('difference', result)
        
        # Trial balance should be balanced
        self.assertTrue(result['is_balanced'], "Trial balance should be balanced")
        self.assertAlmostEqual(result['difference'], 0, places=2)
    
    def test_account_balance_validation(self):
        """Test individual account balance validation"""
        fiscal_period = "2024-01"
        result = self.validator.validate_account_balances(fiscal_period)
        
        self.assertIn('account_validations', result)
        self.assertIn('total_accounts', result)
        self.assertIn('passed_accounts', result)
        self.assertIn('failed_accounts', result)
        
        self.assertGreater(result['total_accounts'], 0, "Should validate accounts")
    
    def test_custom_validation_rules(self):
        """Test custom validation rules execution"""
        fiscal_period = "2024-01"
        result = self.validator.run_custom_validation_rules(fiscal_period)
        
        self.assertIn('rule_results', result)
        self.assertIn('total_rules', result)
        self.assertIn('passed_rules', result)
        self.assertIn('failed_rules', result)
        
        # Should have some validation rules
        self.assertGreater(result['total_rules'], 0, "Should have validation rules")
    
    def test_comprehensive_validation_report(self):
        """Test comprehensive validation report generation"""
        fiscal_period = "2024-01"
        report = self.validator.generate_validation_report(fiscal_period)
        
        self.assertIn('overall_status', report)
        self.assertIn('summary', report)
        self.assertIn('validations', report)
        
        # Check all validation sections
        validations = report['validations']
        self.assertIn('trial_balance', validations)
        self.assertIn('account_balances', validations)
        self.assertIn('custom_rules', validations)
        self.assertIn('financial_ratios', validations)


class TestReportGenerator(unittest.TestCase):
    """Test financial report generation"""
    
    def setUp(self):
        self.test_db = tempfile.mktemp(suffix='.db')
        self.generator = SyntheticDataGenerator(self.test_db)
        self.generator.generate_sample_data("2024-01-01", "2024-01-31")
        self.generator.close()
        
        self.report_generator = ReportGenerator(self.test_db)
    
    def tearDown(self):
        self.report_generator.close()
        if os.path.exists(self.test_db):
            os.remove(self.test_db)
    
    def test_trial_balance_generation(self):
        """Test trial balance report generation"""
        fiscal_period = "2024-01"
        report = self.report_generator.generate_trial_balance(fiscal_period)
        
        self.assertEqual(report['report_type'], 'Trial Balance')
        self.assertEqual(report['fiscal_period'], fiscal_period)
        self.assertIn('lines', report)
        self.assertIn('total_debits', report)
        self.assertIn('total_credits', report)
        self.assertIn('is_balanced', report)
        
        # Should have account lines
        self.assertGreater(len(report['lines']), 0, "Should have account lines")
        
        # Should be balanced
        self.assertTrue(report['is_balanced'], "Trial balance should be balanced")
    
    def test_balance_sheet_generation(self):
        """Test balance sheet report generation"""
        fiscal_period = "2024-01"
        report = self.report_generator.generate_balance_sheet(fiscal_period)
        
        self.assertEqual(report['report_type'], 'Balance Sheet')
        self.assertIn('assets', report)
        self.assertIn('liabilities', report)
        self.assertIn('equity', report)
        self.assertIn('is_balanced', report)
        
        # Check structure
        assets = report['assets']
        self.assertIn('total_assets', assets)
        
        liabilities = report['liabilities']
        self.assertIn('total_liabilities', liabilities)
        
        equity = report['equity']
        self.assertIn('total_equity', equity)
    
    def test_income_statement_generation(self):
        """Test income statement report generation"""
        fiscal_period = "2024-01"
        report = self.report_generator.generate_income_statement(fiscal_period)
        
        self.assertEqual(report['report_type'], 'Income Statement')
        self.assertIn('revenue', report)
        self.assertIn('expenses', report)
        self.assertIn('net_income', report)
        
        # Check structure
        revenue = report['revenue']
        self.assertIn('total_revenue', revenue)
        
        expenses = report['expenses']
        self.assertIn('total_expenses', expenses)
    
    def test_csv_export(self):
        """Test CSV export functionality"""
        fiscal_period = "2024-01"
        report = self.report_generator.generate_trial_balance(fiscal_period)
        
        csv_filename = f"test_trial_balance_{fiscal_period}.csv"
        result_filename = self.report_generator.export_report_to_csv(report, csv_filename)
        
        self.assertTrue(os.path.exists(result_filename), "CSV file should be created")
        
        # Check file has content
        with open(result_filename, 'r') as f:
            content = f.read()
            self.assertIn('Trial Balance', content)
            self.assertIn(fiscal_period, content)
        
        # Cleanup
        os.remove(result_filename)


class TestChecklistManager(unittest.TestCase):
    """Test checklist management system"""
    
    def setUp(self):
        self.test_db = tempfile.mktemp(suffix='.db')
        self.generator = SyntheticDataGenerator(self.test_db)
        self.generator.generate_sample_data("2024-01-01", "2024-01-31")
        self.generator.close()
        
        self.checklist_manager = ChecklistManager(self.test_db)
    
    def tearDown(self):
        self.checklist_manager.close()
        if os.path.exists(self.test_db):
            os.remove(self.test_db)
    
    def test_process_creation(self):
        """Test month-end process creation"""
        fiscal_period = "2024-01"
        process_id = self.checklist_manager.start_month_end_process(fiscal_period)
        
        self.assertIsInstance(process_id, int)
        self.assertGreater(process_id, 0)
        
        # Check process status
        status = self.checklist_manager.get_process_status(process_id)
        self.assertEqual(status['fiscal_period'], fiscal_period)
        self.assertIn('checklist_items', status)
        self.assertGreater(len(status['checklist_items']), 0)
    
    def test_checklist_item_management(self):
        """Test checklist item start and completion"""
        fiscal_period = "2024-01"
        process_id = self.checklist_manager.start_month_end_process(fiscal_period)
        
        status = self.checklist_manager.get_process_status(process_id)
        
        # Find a manual item that can be started
        manual_items = [
            item for item in status['checklist_items']
            if not item['is_automated'] and item['can_start']
        ]
        
        if manual_items:
            item = manual_items[0]
            item_id = item['item_id']
            
            # Start the item
            success = self.checklist_manager.start_checklist_item(process_id, item_id)
            self.assertTrue(success, "Should be able to start item")
            
            # Complete the item
            from checklist_manager import TaskStatus
            success = self.checklist_manager.complete_checklist_item(
                process_id, item_id, TaskStatus.COMPLETED, "Test completion"
            )
            self.assertTrue(success, "Should be able to complete item")
    
    def test_automated_items_execution(self):
        """Test automated checklist items execution"""
        fiscal_period = "2024-01"
        process_id = self.checklist_manager.start_month_end_process(fiscal_period)
        
        # Run automated items
        results = self.checklist_manager.run_automated_items(process_id)
        
        self.assertIn('executed_items', results)
        self.assertIn('successful_items', results)
        self.assertIn('failed_items', results)
        self.assertIn('skipped_items', results)
        
        # Should have attempted some automated items
        total_attempted = (results['successful_items'] + 
                          results['failed_items'] + 
                          results['skipped_items'])
        self.assertGreater(total_attempted, 0, "Should attempt automated items")


class TestMainOrchestrator(unittest.TestCase):
    """Test main orchestrator functionality"""
    
    def setUp(self):
        self.test_db = tempfile.mktemp(suffix='.db')
        self.automation = MonthEndAutomation(self.test_db, "ERROR")  # Reduce log noise
    
    def tearDown(self):
        if os.path.exists(self.test_db):
            os.remove(self.test_db)
    
    def test_database_setup(self):
        """Test database setup functionality"""
        success = self.automation.setup_database(generate_sample_data=True)
        self.assertTrue(success, "Database setup should succeed")
        
        # Verify database exists and has data
        self.assertTrue(os.path.exists(self.test_db), "Database file should exist")
        
        conn = sqlite3.connect(self.test_db)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM accounts")
        account_count = cursor.fetchone()[0]
        self.assertGreater(account_count, 0, "Should have accounts")
        
        conn.close()
    
    def test_month_end_close_process(self):
        """Test complete month-end close process"""
        # Setup database first
        self.automation.setup_database(generate_sample_data=True)
        
        fiscal_period = "2024-01"
        results = self.automation.run_month_end_close(fiscal_period, auto_run=True)
        
        self.assertIn('success', results)
        self.assertIn('process_id', results)
        self.assertIn('steps', results)
        
        if results['success']:
            self.assertIsNotNone(results['process_id'])
            
            steps = results['steps']
            if 'automated_items' in steps:
                self.assertIn('executed_items', steps['automated_items'])
            
            if 'final_reports' in steps:
                reports = steps['final_reports']
                self.assertIn('trial_balance', reports)
                self.assertIn('validation', reports)
    
    def test_individual_module_execution(self):
        """Test individual module execution through orchestrator"""
        # Setup database first
        self.automation.setup_database(generate_sample_data=True)
        
        fiscal_period = "2024-01"
        
        # Test journal automation
        journal_results = self.automation.run_journal_automation(fiscal_period)
        self.assertIn('success', journal_results)
        
        # Test balance validation
        validation_results = self.automation.run_balance_validation(fiscal_period)
        self.assertIn('success', validation_results)
        
        # Test report generation
        report_results = self.automation.generate_reports(fiscal_period)
        self.assertIn('success', report_results)


class TestIntegration(unittest.TestCase):
    """Integration tests for the complete system"""
    
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.test_db = os.path.join(self.test_dir, "test_accounting.db")
        
        # Setup logging to reduce noise
        logging.getLogger().setLevel(logging.ERROR)
    
    def tearDown(self):
        shutil.rmtree(self.test_dir)
    
    def test_complete_month_end_cycle(self):
        """Test a complete month-end close cycle"""
        # 1. Setup database with sample data
        automation = MonthEndAutomation(self.test_db, "ERROR")
        success = automation.setup_database(generate_sample_data=True)
        self.assertTrue(success, "Database setup should succeed")
        
        # 2. Run month-end close
        fiscal_period = "2024-01"
        results = automation.run_month_end_close(fiscal_period, auto_run=True)
        
        self.assertTrue(results['success'], f"Month-end close should succeed: {results.get('error', '')}")
        self.assertIsNotNone(results['process_id'])
        
        # 3. Verify reports were generated
        steps = results.get('steps', {})
        final_reports = steps.get('final_reports', {})
        
        self.assertIn('trial_balance', final_reports)
        self.assertIn('balance_sheet', final_reports)
        self.assertIn('income_statement', final_reports)
        self.assertIn('validation', final_reports)
        
        # 4. Check trial balance is balanced
        trial_balance = final_reports['trial_balance']
        if trial_balance.get('success'):
            self.assertTrue(trial_balance.get('is_balanced'), "Trial balance should be balanced")
        
        # 5. Check validation passed
        validation = final_reports['validation']
        if validation.get('success'):
            self.assertIn(validation.get('overall_status'), ['PASS', 'WARNING'], 
                         "Validation should pass or have warnings only")
    
    def test_error_handling(self):
        """Test error handling in various scenarios"""
        # Test with non-existent database
        automation = MonthEndAutomation("non_existent.db", "ERROR")
        
        # Should handle missing database gracefully
        results = automation.run_journal_automation("2024-01")
        self.assertFalse(results['success'])
        self.assertIn('error', results)
    
    def test_data_consistency(self):
        """Test data consistency across modules"""
        automation = MonthEndAutomation(self.test_db, "ERROR")
        automation.setup_database(generate_sample_data=True)
        
        fiscal_period = "2024-01"
        
        # Generate reports
        report_results = automation.generate_reports(fiscal_period)
        self.assertTrue(report_results['success'])
        
        reports = report_results['reports']
        
        # Check trial balance consistency
        if 'trial_balance' in reports:
            trial_balance = reports['trial_balance']['data']
            total_debits = trial_balance['total_debits']
            total_credits = trial_balance['total_credits']
            
            self.assertAlmostEqual(total_debits, total_credits, places=2,
                                 msg="Trial balance should be balanced")
        
        # Check balance sheet consistency
        if 'balance_sheet' in reports:
            balance_sheet = reports['balance_sheet']['data']
            total_assets = balance_sheet['assets']['total_assets']
            total_liab_equity = balance_sheet['total_liabilities_equity']
            
            self.assertAlmostEqual(total_assets, total_liab_equity, places=2,
                                 msg="Balance sheet should balance")


def run_test_suite():
    """Run the complete test suite"""
    # Create test suite
    test_suite = unittest.TestSuite()
    
    # Add all test classes
    test_classes = [
        TestSyntheticDataGenerator,
        TestJournalAutomation,
        TestBalanceValidation,
        TestReportGenerator,
        TestChecklistManager,
        TestMainOrchestrator,
        TestIntegration
    ]
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # Summary
    print(f"\n{'='*50}")
    print(f"TEST SUMMARY")
    print(f"{'='*50}")
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success rate: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
    
    if result.failures:
        print(f"\nFAILURES:")
        for test, traceback in result.failures:
            print(f"- {test}: {traceback.split('AssertionError:')[-1].strip()}")
    
    if result.errors:
        print(f"\nERRORS:")
        for test, traceback in result.errors:
            print(f"- {test}: {traceback.split('Exception:')[-1].strip()}")
    
    return result.wasSuccessful()


if __name__ == "__main__":
    # Setup logging for tests
    logging.basicConfig(level=logging.ERROR)
    
    print("Starting Month-End Close Automation Suite Test Suite")
    print("="*60)
    
    success = run_test_suite()
    
    if success:
        print("\n🎉 All tests passed!")
        exit(0)
    else:
        print("\n❌ Some tests failed!")
        exit(1)