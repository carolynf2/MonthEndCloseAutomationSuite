"""
Month-End Close Automation Suite - Main Orchestrator
Main application that coordinates all month-end close activities
"""

import argparse
import logging
import sys
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import os

# Import our modules
from synthetic_data_generator import SyntheticDataGenerator
from journal_automation import JournalAutomation
from balance_validation import BalanceValidator
from report_generator import ReportGenerator
from checklist_manager import ChecklistManager


class MonthEndAutomation:
    def __init__(self, db_path: str = "accounting.db", log_level: str = "INFO"):
        self.db_path = db_path
        self.setup_logging(log_level)
        self.logger = logging.getLogger(__name__)
        
        # Initialize components
        self.journal_automation = None
        self.balance_validator = None
        self.report_generator = None
        self.checklist_manager = None
        
    def setup_logging(self, log_level: str):
        """Setup logging configuration"""
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        logging.basicConfig(
            level=getattr(logging, log_level.upper()),
            format=log_format,
            handlers=[
                logging.FileHandler(f'month_end_automation_{datetime.now().strftime("%Y%m%d")}.log'),
                logging.StreamHandler(sys.stdout)
            ]
        )
    
    def initialize_components(self):
        """Initialize all automation components"""
        self.logger.info("Initializing automation components")
        
        try:
            self.journal_automation = JournalAutomation(self.db_path)
            self.balance_validator = BalanceValidator(self.db_path)
            self.report_generator = ReportGenerator(self.db_path)
            self.checklist_manager = ChecklistManager(self.db_path)
            
            self.logger.info("All components initialized successfully")
            return True
        
        except Exception as e:
            self.logger.error(f"Error initializing components: {str(e)}")
            return False
    
    def setup_database(self, generate_sample_data: bool = False):
        """Setup database with sample data if requested"""
        self.logger.info("Setting up database")
        
        try:
            generator = SyntheticDataGenerator(self.db_path)
            
            if generate_sample_data:
                self.logger.info("Generating sample data...")
                generator.generate_sample_data()
                self.logger.info("Sample data generated successfully")
            else:
                # Just create the schema and basic configuration data
                generator.generate_chart_of_accounts()
                generator.generate_auto_journal_rules()
                generator.generate_validation_rules()
                generator.generate_checklist_items()
                self.logger.info("Database schema and configuration created")
            
            generator.close()
            return True
        
        except Exception as e:
            self.logger.error(f"Error setting up database: {str(e)}")
            return False
    
    def run_month_end_close(self, fiscal_period: str, auto_run: bool = False) -> Dict:
        """Run the complete month-end close process"""
        self.logger.info(f"Starting month-end close for period {fiscal_period}")
        
        if not self.initialize_components():
            return {"success": False, "error": "Failed to initialize components"}
        
        results = {
            "fiscal_period": fiscal_period,
            "start_time": datetime.now().isoformat(),
            "success": True,
            "process_id": None,
            "steps": {}
        }
        
        try:
            # Start the checklist process
            process_id = self.checklist_manager.start_month_end_process(fiscal_period, "Automation System")
            results["process_id"] = process_id
            
            if auto_run:
                # Run automated items
                auto_results = self.checklist_manager.run_automated_items(process_id)
                results["steps"]["automated_items"] = auto_results
                
                # Check if we can complete the process
                status = self.checklist_manager.get_process_status(process_id)
                pending_manual_items = [
                    item for item in status["checklist_items"] 
                    if item["status"] == "PENDING" and not item["is_automated"] and item["can_start"]
                ]
                
                if not pending_manual_items:
                    # All automated items completed, try to close the process
                    if self.checklist_manager.complete_month_end_process(process_id):
                        results["steps"]["process_completion"] = {"success": True, "message": "Process completed automatically"}
                    else:
                        results["steps"]["process_completion"] = {"success": False, "message": "Could not complete process automatically"}
                else:
                    results["steps"]["manual_items_pending"] = {
                        "count": len(pending_manual_items),
                        "items": [item["item_name"] for item in pending_manual_items]
                    }
            
            # Generate final reports regardless of automation
            final_reports = self._generate_final_reports(fiscal_period)
            results["steps"]["final_reports"] = final_reports
            
            results["end_time"] = datetime.now().isoformat()
            
        except Exception as e:
            self.logger.error(f"Error during month-end close: {str(e)}")
            results["success"] = False
            results["error"] = str(e)
            results["end_time"] = datetime.now().isoformat()
        
        finally:
            self._cleanup_components()
        
        return results
    
    def _generate_final_reports(self, fiscal_period: str) -> Dict:
        """Generate final reports for the period"""
        self.logger.info(f"Generating final reports for {fiscal_period}")
        
        reports = {}
        
        try:
            # Trial Balance
            trial_balance = self.report_generator.generate_trial_balance(fiscal_period)
            csv_file = self.report_generator.export_report_to_csv(
                trial_balance, f"trial_balance_{fiscal_period}.csv"
            )
            reports["trial_balance"] = {
                "success": True,
                "csv_file": csv_file,
                "is_balanced": trial_balance["is_balanced"],
                "total_debits": trial_balance["total_debits"],
                "total_credits": trial_balance["total_credits"]
            }
            
            # Balance Sheet
            balance_sheet = self.report_generator.generate_balance_sheet(fiscal_period)
            csv_file = self.report_generator.export_report_to_csv(
                balance_sheet, f"balance_sheet_{fiscal_period}.csv"
            )
            reports["balance_sheet"] = {
                "success": True,
                "csv_file": csv_file,
                "is_balanced": balance_sheet["is_balanced"],
                "total_assets": balance_sheet["assets"]["total_assets"],
                "total_liabilities_equity": balance_sheet["total_liabilities_equity"]
            }
            
            # Income Statement
            income_statement = self.report_generator.generate_income_statement(fiscal_period)
            csv_file = self.report_generator.export_report_to_csv(
                income_statement, f"income_statement_{fiscal_period}.csv"
            )
            reports["income_statement"] = {
                "success": True,
                "csv_file": csv_file,
                "total_revenue": income_statement["revenue"]["total_revenue"],
                "total_expenses": income_statement["expenses"]["total_expenses"],
                "net_income": income_statement["net_income"]
            }
            
            # Validation Report
            validation_report = self.balance_validator.generate_validation_report(fiscal_period)
            reports["validation"] = {
                "success": True,
                "overall_status": validation_report["overall_status"],
                "total_validations": validation_report["summary"]["total_validations"],
                "passed_validations": validation_report["summary"]["passed_validations"],
                "failed_validations": validation_report["summary"]["failed_validations"],
                "warnings": validation_report["summary"]["warnings"]
            }
            
        except Exception as e:
            self.logger.error(f"Error generating reports: {str(e)}")
            reports["error"] = str(e)
        
        return reports
    
    def run_journal_automation(self, fiscal_period: str) -> Dict:
        """Run only journal entry automation"""
        self.logger.info(f"Running journal automation for {fiscal_period}")
        
        if not self.initialize_components():
            return {"success": False, "error": "Failed to initialize components"}
        
        try:
            results = self.journal_automation.process_month_end_automation(fiscal_period)
            self._cleanup_components()
            return {"success": True, "results": results}
        
        except Exception as e:
            self.logger.error(f"Error in journal automation: {str(e)}")
            self._cleanup_components()
            return {"success": False, "error": str(e)}
    
    def run_balance_validation(self, fiscal_period: str) -> Dict:
        """Run only balance validation"""
        self.logger.info(f"Running balance validation for {fiscal_period}")
        
        if not self.initialize_components():
            return {"success": False, "error": "Failed to initialize components"}
        
        try:
            results = self.balance_validator.generate_validation_report(fiscal_period)
            self._cleanup_components()
            return {"success": True, "results": results}
        
        except Exception as e:
            self.logger.error(f"Error in balance validation: {str(e)}")
            self._cleanup_components()
            return {"success": False, "error": str(e)}
    
    def generate_reports(self, fiscal_period: str, report_types: List[str] = None) -> Dict:
        """Generate specific reports"""
        self.logger.info(f"Generating reports for {fiscal_period}")
        
        if not self.initialize_components():
            return {"success": False, "error": "Failed to initialize components"}
        
        if not report_types:
            report_types = ["trial_balance", "balance_sheet", "income_statement"]
        
        results = {"success": True, "reports": {}}
        
        try:
            for report_type in report_types:
                if report_type == "trial_balance":
                    report = self.report_generator.generate_trial_balance(fiscal_period)
                    csv_file = self.report_generator.export_report_to_csv(report)
                    results["reports"]["trial_balance"] = {"data": report, "csv_file": csv_file}
                
                elif report_type == "balance_sheet":
                    report = self.report_generator.generate_balance_sheet(fiscal_period)
                    csv_file = self.report_generator.export_report_to_csv(report)
                    results["reports"]["balance_sheet"] = {"data": report, "csv_file": csv_file}
                
                elif report_type == "income_statement":
                    report = self.report_generator.generate_income_statement(fiscal_period)
                    csv_file = self.report_generator.export_report_to_csv(report)
                    results["reports"]["income_statement"] = {"data": report, "csv_file": csv_file}
                
                elif report_type == "general_ledger":
                    report = self.report_generator.generate_general_ledger(fiscal_period)
                    results["reports"]["general_ledger"] = {"data": report}
        
        except Exception as e:
            self.logger.error(f"Error generating reports: {str(e)}")
            results["success"] = False
            results["error"] = str(e)
        
        finally:
            self._cleanup_components()
        
        return results
    
    def get_process_status(self, process_id: int) -> Dict:
        """Get the status of a month-end process"""
        if not self.initialize_components():
            return {"success": False, "error": "Failed to initialize components"}
        
        try:
            status = self.checklist_manager.get_process_status(process_id)
            self._cleanup_components()
            return {"success": True, "status": status}
        
        except Exception as e:
            self.logger.error(f"Error getting process status: {str(e)}")
            self._cleanup_components()
            return {"success": False, "error": str(e)}
    
    def _cleanup_components(self):
        """Clean up database connections"""
        components = [
            self.journal_automation,
            self.balance_validator,
            self.report_generator,
            self.checklist_manager
        ]
        
        for component in components:
            if component:
                try:
                    component.close()
                except:
                    pass


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(description="Month-End Close Automation Suite")
    
    parser.add_argument("command", choices=[
        "setup", "run", "journal", "validate", "reports", "status", "interactive"
    ], help="Command to execute")
    
    parser.add_argument("--period", help="Fiscal period (YYYY-MM)", 
                       default=datetime.now().strftime("%Y-%m"))
    
    parser.add_argument("--db", help="Database path", default="accounting.db")
    
    parser.add_argument("--auto", action="store_true", 
                       help="Run automation without manual intervention")
    
    parser.add_argument("--sample-data", action="store_true",
                       help="Generate sample data during setup")
    
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                       default="INFO", help="Logging level")
    
    parser.add_argument("--process-id", type=int, help="Process ID for status command")
    
    parser.add_argument("--reports", nargs="+", 
                       choices=["trial_balance", "balance_sheet", "income_statement", "general_ledger"],
                       help="Specific reports to generate")
    
    args = parser.parse_args()
    
    # Initialize automation system
    automation = MonthEndAutomation(args.db, args.log_level)
    
    if args.command == "setup":
        print("Setting up database...")
        success = automation.setup_database(args.sample_data)
        print("Setup completed successfully!" if success else "Setup failed!")
        return 0 if success else 1
    
    elif args.command == "run":
        print(f"Running month-end close for period {args.period}...")
        results = automation.run_month_end_close(args.period, args.auto)
        
        print(f"Month-end close {'completed' if results['success'] else 'failed'}")
        if results.get("process_id"):
            print(f"Process ID: {results['process_id']}")
        
        if "steps" in results and "final_reports" in results["steps"]:
            reports = results["steps"]["final_reports"]
            if "trial_balance" in reports:
                tb = reports["trial_balance"]
                print(f"Trial Balance: {'Balanced' if tb.get('is_balanced') else 'NOT BALANCED'}")
            
            if "validation" in reports:
                val = reports["validation"]
                print(f"Validation: {val.get('overall_status')} ({val.get('passed_validations')}/{val.get('total_validations')} passed)")
        
        if not results["success"]:
            print(f"Error: {results.get('error', 'Unknown error')}")
            return 1
        
        return 0
    
    elif args.command == "journal":
        print(f"Running journal automation for period {args.period}...")
        results = automation.run_journal_automation(args.period)
        
        if results["success"]:
            auto_results = results["results"]
            print(f"Processed {auto_results['successful_entries']} automated entries")
            print(f"Total amount: ${auto_results['total_amount']}")
        else:
            print(f"Journal automation failed: {results.get('error')}")
            return 1
        
        return 0
    
    elif args.command == "validate":
        print(f"Running balance validation for period {args.period}...")
        results = automation.run_balance_validation(args.period)
        
        if results["success"]:
            report = results["results"]
            print(f"Validation Status: {report['overall_status']}")
            print(f"Passed: {report['summary']['passed_validations']}")
            print(f"Failed: {report['summary']['failed_validations']}")
            print(f"Warnings: {report['summary']['warnings']}")
        else:
            print(f"Balance validation failed: {results.get('error')}")
            return 1
        
        return 0
    
    elif args.command == "reports":
        print(f"Generating reports for period {args.period}...")
        results = automation.generate_reports(args.period, args.reports)
        
        if results["success"]:
            for report_name, report_data in results["reports"].items():
                if "csv_file" in report_data:
                    print(f"{report_name}: {report_data['csv_file']}")
                else:
                    print(f"{report_name}: Generated")
        else:
            print(f"Report generation failed: {results.get('error')}")
            return 1
        
        return 0
    
    elif args.command == "status":
        if not args.process_id:
            print("Error: --process-id required for status command")
            return 1
        
        results = automation.get_process_status(args.process_id)
        
        if results["success"]:
            status = results["status"]
            print(f"Process {args.process_id} Status: {status['status']}")
            print(f"Period: {status['fiscal_period']}")
            print(f"Progress: {status['progress_percentage']:.1f}% ({status['completed_items']}/{status['total_items']})")
            
            # Show pending items
            pending_items = [item for item in status["checklist_items"] if item["status"] == "PENDING"]
            if pending_items:
                print(f"\nPending Items ({len(pending_items)}):")
                for item in pending_items:
                    can_start = " (can start)" if item["can_start"] else " (waiting for dependencies)"
                    print(f"  - {item['item_name']}{can_start}")
        else:
            print(f"Error getting status: {results.get('error')}")
            return 1
        
        return 0
    
    elif args.command == "interactive":
        # Simple interactive mode
        print("Month-End Close Automation Suite - Interactive Mode")
        print("Available commands: setup, run, journal, validate, reports, status, quit")
        
        while True:
            try:
                cmd = input("\n> ").strip().lower()
                
                if cmd == "quit":
                    break
                
                elif cmd == "setup":
                    sample = input("Generate sample data? (y/n): ").lower() == 'y'
                    success = automation.setup_database(sample)
                    print("Setup completed!" if success else "Setup failed!")
                
                elif cmd == "run":
                    period = input(f"Fiscal period ({args.period}): ").strip() or args.period
                    auto = input("Auto-run? (y/n): ").lower() == 'y'
                    results = automation.run_month_end_close(period, auto)
                    print(f"Process {'completed' if results['success'] else 'failed'}")
                    if results.get("process_id"):
                        print(f"Process ID: {results['process_id']}")
                
                elif cmd in ["journal", "validate", "reports", "status"]:
                    print(f"Use command line: python main.py {cmd} --period {args.period}")
                
                else:
                    print("Unknown command. Available: setup, run, journal, validate, reports, status, quit")
            
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")
        
        return 0
    
    else:
        print(f"Unknown command: {args.command}")
        return 1


if __name__ == "__main__":
    sys.exit(main())