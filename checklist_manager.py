"""
Month-End Closing Checklist Management System
Manages and tracks completion of month-end close tasks
"""

import sqlite3
import json
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional, Callable
import logging
from enum import Enum


class TaskStatus(Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"
    FAILED = "FAILED"


class ChecklistManager:
    def __init__(self, db_path: str = "accounting.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        self.logger = logging.getLogger(__name__)
        
        # Registry of automation functions
        self.automation_functions = {}
        self._register_automation_functions()
    
    def _register_automation_functions(self):
        """Register available automation functions"""
        # Import automation modules
        try:
            from journal_automation import JournalAutomation
            from balance_validation import BalanceValidator
            from report_generator import ReportGenerator
            
            # Register functions
            self.automation_functions = {
                'post_automated_entries': self._post_automated_entries,
                'post_depreciation': self._post_depreciation,
                'validate_balances': self._validate_balances,
                'generate_reports': self._generate_reports,
                'close_period': self._close_period
            }
        except ImportError as e:
            self.logger.warning(f"Could not import automation modules: {e}")
    
    def start_month_end_process(self, fiscal_period: str, assigned_to: str = "System") -> int:
        """Start a new month-end close process"""
        self.logger.info(f"Starting month-end process for period {fiscal_period}")
        
        # Create process execution record
        self.cursor.execute("""
            INSERT INTO process_execution 
            (fiscal_period, process_type, status, created_by, details)
            VALUES (?, ?, ?, ?, ?)
        """, (fiscal_period, "MONTH_END_CLOSE", "RUNNING", assigned_to, 
             json.dumps({"start_reason": "Manual start", "fiscal_period": fiscal_period})))
        
        process_id = self.cursor.lastrowid
        
        # Initialize checklist items for this process
        self._initialize_checklist_execution(process_id)
        
        self.conn.commit()
        
        self.logger.info(f"Started month-end process {process_id} for period {fiscal_period}")
        return process_id
    
    def _initialize_checklist_execution(self, process_execution_id: int):
        """Initialize checklist execution records for a process"""
        # Get active checklist items
        self.cursor.execute("""
            SELECT item_id, item_name, assigned_to, is_automated
            FROM checklist_items
            WHERE is_active = TRUE
            ORDER BY sort_order
        """)
        
        items = self.cursor.fetchall()
        
        for item_id, item_name, assigned_to, is_automated in items:
            self.cursor.execute("""
                INSERT INTO checklist_execution 
                (process_execution_id, item_id, status, assigned_to)
                VALUES (?, ?, ?, ?)
            """, (process_execution_id, item_id, TaskStatus.PENDING.value, assigned_to))
        
        self.logger.info(f"Initialized {len(items)} checklist items for process {process_execution_id}")
    
    def get_process_status(self, process_execution_id: int) -> Dict:
        """Get the current status of a month-end process"""
        # Get process details
        self.cursor.execute("""
            SELECT fiscal_period, process_type, status, start_time, end_time, 
                   error_message, details, created_by
            FROM process_execution
            WHERE execution_id = ?
        """, (process_execution_id,))
        
        process_result = self.cursor.fetchone()
        if not process_result:
            return {"error": "Process not found"}
        
        fiscal_period, process_type, status, start_time, end_time, error_message, details, created_by = process_result
        
        # Get checklist status
        self.cursor.execute("""
            SELECT ce.item_id, ci.item_name, ci.category, ci.description,
                   ce.status, ce.assigned_to, ce.start_time, ce.completion_time,
                   ce.notes, ci.estimated_duration, ci.is_automated,
                   ci.automation_function, ci.depends_on_items
            FROM checklist_execution ce
            JOIN checklist_items ci ON ce.item_id = ci.item_id
            WHERE ce.process_execution_id = ?
            ORDER BY ci.sort_order
        """, (process_execution_id,))
        
        checklist_items = []
        status_counts = {status.value: 0 for status in TaskStatus}
        
        for row in self.cursor.fetchall():
            (item_id, item_name, category, description, item_status, assigned_to,
             start_time, completion_time, notes, estimated_duration, is_automated,
             automation_function, depends_on_items) = row
            
            # Parse dependencies
            dependencies = json.loads(depends_on_items) if depends_on_items else []
            
            item_data = {
                'item_id': item_id,
                'item_name': item_name,
                'category': category,
                'description': description,
                'status': item_status,
                'assigned_to': assigned_to,
                'start_time': start_time,
                'completion_time': completion_time,
                'notes': notes,
                'estimated_duration': estimated_duration,
                'is_automated': bool(is_automated),
                'automation_function': automation_function,
                'dependencies': dependencies,
                'can_start': self._can_start_item(item_id, dependencies, process_execution_id)
            }
            
            checklist_items.append(item_data)
            status_counts[item_status] += 1
        
        # Calculate progress
        total_items = len(checklist_items)
        completed_items = status_counts[TaskStatus.COMPLETED.value] + status_counts[TaskStatus.SKIPPED.value]
        progress_percentage = (completed_items / total_items * 100) if total_items > 0 else 0
        
        return {
            'process_execution_id': process_execution_id,
            'fiscal_period': fiscal_period,
            'process_type': process_type,
            'status': status,
            'start_time': start_time,
            'end_time': end_time,
            'error_message': error_message,
            'details': json.loads(details) if details else {},
            'created_by': created_by,
            'checklist_items': checklist_items,
            'status_summary': status_counts,
            'progress_percentage': progress_percentage,
            'total_items': total_items,
            'completed_items': completed_items
        }
    
    def _can_start_item(self, item_id: int, dependencies: List[int], process_execution_id: int) -> bool:
        """Check if an item can be started based on its dependencies"""
        if not dependencies:
            return True
        
        # Check if all dependencies are completed
        placeholders = ','.join('?' * len(dependencies))
        self.cursor.execute(f"""
            SELECT COUNT(*) as completed_count
            FROM checklist_execution
            WHERE process_execution_id = ? AND item_id IN ({placeholders})
                AND status IN (?, ?)
        """, [process_execution_id] + dependencies + [TaskStatus.COMPLETED.value, TaskStatus.SKIPPED.value])
        
        completed_count = self.cursor.fetchone()[0]
        return completed_count == len(dependencies)
    
    def start_checklist_item(self, process_execution_id: int, item_id: int, 
                           assigned_to: str = None, notes: str = None) -> bool:
        """Start a checklist item"""
        # Get item details
        self.cursor.execute("""
            SELECT ci.item_name, ci.depends_on_items, ce.status, ce.assigned_to
            FROM checklist_items ci
            JOIN checklist_execution ce ON ci.item_id = ce.item_id
            WHERE ce.process_execution_id = ? AND ce.item_id = ?
        """, (process_execution_id, item_id))
        
        result = self.cursor.fetchone()
        if not result:
            self.logger.error(f"Checklist item {item_id} not found for process {process_execution_id}")
            return False
        
        item_name, depends_on_items, current_status, current_assigned_to = result
        
        # Check if item can be started
        dependencies = json.loads(depends_on_items) if depends_on_items else []
        if not self._can_start_item(item_id, dependencies, process_execution_id):
            self.logger.warning(f"Cannot start item {item_name} - dependencies not met")
            return False
        
        # Check current status
        if current_status != TaskStatus.PENDING.value:
            self.logger.warning(f"Item {item_name} is not in PENDING status (current: {current_status})")
            return False
        
        # Update status to IN_PROGRESS
        update_assigned_to = assigned_to or current_assigned_to
        update_notes = notes or f"Started by {assigned_to or 'System'}"
        
        self.cursor.execute("""
            UPDATE checklist_execution 
            SET status = ?, assigned_to = ?, start_time = ?, notes = ?
            WHERE process_execution_id = ? AND item_id = ?
        """, (TaskStatus.IN_PROGRESS.value, update_assigned_to, datetime.now().isoformat(),
             update_notes, process_execution_id, item_id))
        
        self.conn.commit()
        
        self.logger.info(f"Started checklist item: {item_name}")
        return True
    
    def complete_checklist_item(self, process_execution_id: int, item_id: int,
                              status: TaskStatus = TaskStatus.COMPLETED,
                              notes: str = None, assigned_to: str = None) -> bool:
        """Complete a checklist item"""
        # Get item details
        self.cursor.execute("""
            SELECT ci.item_name, ce.status
            FROM checklist_items ci
            JOIN checklist_execution ce ON ci.item_id = ce.item_id
            WHERE ce.process_execution_id = ? AND ce.item_id = ?
        """, (process_execution_id, item_id))
        
        result = self.cursor.fetchone()
        if not result:
            self.logger.error(f"Checklist item {item_id} not found for process {process_execution_id}")
            return False
        
        item_name, current_status = result
        
        # Update status
        completion_time = datetime.now().isoformat()
        update_notes = notes or f"Completed with status: {status.value}"
        
        update_query = """
            UPDATE checklist_execution 
            SET status = ?, completion_time = ?, notes = ?
        """
        params = [status.value, completion_time, update_notes]
        
        if assigned_to:
            update_query += ", assigned_to = ?"
            params.append(assigned_to)
        
        update_query += " WHERE process_execution_id = ? AND item_id = ?"
        params.extend([process_execution_id, item_id])
        
        self.cursor.execute(update_query, params)
        self.conn.commit()
        
        self.logger.info(f"Completed checklist item: {item_name} with status: {status.value}")
        return True
    
    def execute_automated_item(self, process_execution_id: int, item_id: int) -> bool:
        """Execute an automated checklist item"""
        # Get item details
        self.cursor.execute("""
            SELECT ci.item_name, ci.automation_function, ci.is_automated, pe.fiscal_period
            FROM checklist_items ci
            JOIN checklist_execution ce ON ci.item_id = ce.item_id
            JOIN process_execution pe ON ce.process_execution_id = pe.execution_id
            WHERE ce.process_execution_id = ? AND ce.item_id = ?
        """, (process_execution_id, item_id))
        
        result = self.cursor.fetchone()
        if not result:
            self.logger.error(f"Checklist item {item_id} not found for process {process_execution_id}")
            return False
        
        item_name, automation_function, is_automated, fiscal_period = result
        
        if not is_automated or not automation_function:
            self.logger.error(f"Item {item_name} is not automated")
            return False
        
        # Start the item
        if not self.start_checklist_item(process_execution_id, item_id, "System", "Starting automated execution"):
            return False
        
        try:
            # Execute automation function
            if automation_function in self.automation_functions:
                success = self.automation_functions[automation_function](fiscal_period, process_execution_id, item_id)
                
                if success:
                    self.complete_checklist_item(
                        process_execution_id, item_id, TaskStatus.COMPLETED,
                        f"Automated execution completed successfully"
                    )
                    return True
                else:
                    self.complete_checklist_item(
                        process_execution_id, item_id, TaskStatus.FAILED,
                        f"Automated execution failed"
                    )
                    return False
            else:
                self.logger.error(f"Automation function '{automation_function}' not found")
                self.complete_checklist_item(
                    process_execution_id, item_id, TaskStatus.FAILED,
                    f"Automation function '{automation_function}' not found"
                )
                return False
        
        except Exception as e:
            self.logger.error(f"Error executing automated item {item_name}: {str(e)}")
            self.complete_checklist_item(
                process_execution_id, item_id, TaskStatus.FAILED,
                f"Error: {str(e)}"
            )
            return False
    
    def run_automated_items(self, process_execution_id: int) -> Dict:
        """Run all available automated checklist items"""
        self.logger.info(f"Running automated items for process {process_execution_id}")
        
        # Get automated items that can be started
        self.cursor.execute("""
            SELECT ce.item_id, ci.item_name, ci.automation_function, ci.depends_on_items
            FROM checklist_execution ce
            JOIN checklist_items ci ON ce.item_id = ci.item_id
            WHERE ce.process_execution_id = ? AND ci.is_automated = TRUE 
                AND ce.status = ?
            ORDER BY ci.sort_order
        """, (process_execution_id, TaskStatus.PENDING.value))
        
        automated_items = self.cursor.fetchall()
        
        results = {
            'process_execution_id': process_execution_id,
            'executed_items': [],
            'successful_items': 0,
            'failed_items': 0,
            'skipped_items': 0
        }
        
        for item_id, item_name, automation_function, depends_on_items in automated_items:
            # Check dependencies
            dependencies = json.loads(depends_on_items) if depends_on_items else []
            if not self._can_start_item(item_id, dependencies, process_execution_id):
                results['skipped_items'] += 1
                results['executed_items'].append({
                    'item_id': item_id,
                    'item_name': item_name,
                    'status': 'SKIPPED',
                    'reason': 'Dependencies not met'
                })
                continue
            
            # Execute the item
            success = self.execute_automated_item(process_execution_id, item_id)
            
            if success:
                results['successful_items'] += 1
                status = 'COMPLETED'
            else:
                results['failed_items'] += 1
                status = 'FAILED'
            
            results['executed_items'].append({
                'item_id': item_id,
                'item_name': item_name,
                'status': status,
                'automation_function': automation_function
            })
        
        self.logger.info(f"Automated execution complete. Success: {results['successful_items']}, Failed: {results['failed_items']}, Skipped: {results['skipped_items']}")
        return results
    
    def _post_automated_entries(self, fiscal_period: str, process_execution_id: int, item_id: int) -> bool:
        """Automation function: Post automated journal entries"""
        try:
            from journal_automation import JournalAutomation
            
            automation = JournalAutomation(self.db_path)
            results = automation.process_month_end_automation(fiscal_period)
            automation.close()
            
            self.logger.info(f"Posted {results['successful_entries']} automated journal entries")
            return results['failed_entries'] == 0
        
        except Exception as e:
            self.logger.error(f"Error posting automated entries: {str(e)}")
            return False
    
    def _post_depreciation(self, fiscal_period: str, process_execution_id: int, item_id: int) -> bool:
        """Automation function: Post depreciation entries"""
        try:
            from journal_automation import JournalAutomation
            
            automation = JournalAutomation(self.db_path)
            
            # Get depreciation rules only
            rules = [rule for rule in automation.get_active_rules("MONTHLY") 
                    if rule['rule_type'] == 'DEPRECIATION']
            
            success_count = 0
            for rule in rules:
                trans_id = automation.create_automated_journal_entry(rule, fiscal_period)
                if trans_id:
                    success_count += 1
            
            automation.close()
            
            self.logger.info(f"Posted {success_count} depreciation entries")
            return success_count == len(rules)
        
        except Exception as e:
            self.logger.error(f"Error posting depreciation: {str(e)}")
            return False
    
    def _validate_balances(self, fiscal_period: str, process_execution_id: int, item_id: int) -> bool:
        """Automation function: Validate account balances"""
        try:
            from balance_validation import BalanceValidator
            
            validator = BalanceValidator(self.db_path)
            report = validator.generate_validation_report(fiscal_period)
            validator.close()
            
            self.logger.info(f"Balance validation: {report['overall_status']}")
            return report['overall_status'] == 'PASS'
        
        except Exception as e:
            self.logger.error(f"Error validating balances: {str(e)}")
            return False
    
    def _generate_reports(self, fiscal_period: str, process_execution_id: int, item_id: int) -> bool:
        """Automation function: Generate financial reports"""
        try:
            from report_generator import ReportGenerator
            
            generator = ReportGenerator(self.db_path)
            
            # Generate key reports
            trial_balance = generator.generate_trial_balance(fiscal_period)
            balance_sheet = generator.generate_balance_sheet(fiscal_period)
            income_statement = generator.generate_income_statement(fiscal_period)
            
            # Export to CSV
            generator.export_report_to_csv(trial_balance, f"trial_balance_{fiscal_period}.csv")
            generator.export_report_to_csv(balance_sheet, f"balance_sheet_{fiscal_period}.csv")
            generator.export_report_to_csv(income_statement, f"income_statement_{fiscal_period}.csv")
            
            generator.close()
            
            self.logger.info(f"Generated financial reports for {fiscal_period}")
            return True
        
        except Exception as e:
            self.logger.error(f"Error generating reports: {str(e)}")
            return False
    
    def _close_period(self, fiscal_period: str, process_execution_id: int, item_id: int) -> bool:
        """Automation function: Close the accounting period"""
        try:
            from journal_automation import JournalAutomation
            
            automation = JournalAutomation(self.db_path)
            results = automation.create_closing_entries(fiscal_period)
            automation.close()
            
            self.logger.info(f"Period closing complete. Net income: ${results['net_income']}")
            return results['closing_transaction_id'] is not None
        
        except Exception as e:
            self.logger.error(f"Error closing period: {str(e)}")
            return False
    
    def complete_month_end_process(self, process_execution_id: int) -> bool:
        """Complete the month-end process"""
        # Check if all items are completed or skipped
        self.cursor.execute("""
            SELECT COUNT(*) as pending_count
            FROM checklist_execution
            WHERE process_execution_id = ? AND status IN (?, ?)
        """, (process_execution_id, TaskStatus.PENDING.value, TaskStatus.IN_PROGRESS.value))
        
        pending_count = self.cursor.fetchone()[0]
        
        if pending_count > 0:
            self.logger.warning(f"Cannot complete process {process_execution_id} - {pending_count} items still pending")
            return False
        
        # Update process status
        self.cursor.execute("""
            UPDATE process_execution 
            SET status = ?, end_time = ?
            WHERE execution_id = ?
        """, ("COMPLETED", datetime.now().isoformat(), process_execution_id))
        
        self.conn.commit()
        
        self.logger.info(f"Completed month-end process {process_execution_id}")
        return True
    
    def close(self):
        """Close database connection"""
        self.conn.close()


if __name__ == "__main__":
    # Example usage
    manager = ChecklistManager()
    try:
        current_period = datetime.now().strftime("%Y-%m")
        
        # Start month-end process
        process_id = manager.start_month_end_process(current_period)
        print(f"Started process {process_id}")
        
        # Run automated items
        results = manager.run_automated_items(process_id)
        print(f"Executed {len(results['executed_items'])} automated items")
        
        # Get status
        status = manager.get_process_status(process_id)
        print(f"Process progress: {status['progress_percentage']:.1f}%")
        
    finally:
        manager.close()