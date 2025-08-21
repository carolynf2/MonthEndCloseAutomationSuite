"""
Configuration Management for Month-End Close Automation Suite
"""

import os
import json
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass
from pathlib import Path


@dataclass
class DatabaseConfig:
    """Database configuration settings"""
    path: str = "accounting.db"
    backup_path: str = "backups/"
    auto_backup: bool = True
    connection_timeout: int = 30


@dataclass
class LoggingConfig:
    """Logging configuration settings"""
    level: str = "INFO"
    file_path: str = "logs/"
    max_file_size: int = 10  # MB
    backup_count: int = 5
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


@dataclass
class AutomationConfig:
    """Automation configuration settings"""
    auto_run_journal_entries: bool = True
    auto_run_depreciation: bool = True
    auto_run_accruals: bool = True
    auto_generate_reports: bool = True
    auto_validate_balances: bool = True
    parallel_processing: bool = False
    max_workers: int = 4


@dataclass
class ReportConfig:
    """Report configuration settings"""
    output_format: str = "CSV"  # CSV, EXCEL, PDF
    output_path: str = "reports/"
    include_zero_balances: bool = False
    fiscal_year_end: str = "12-31"
    currency_symbol: str = "$"
    decimal_places: int = 2


@dataclass
class ValidationConfig:
    """Validation configuration settings"""
    tolerance_amount: float = 0.01
    tolerance_percentage: float = 0.001
    required_validations: list = None
    warning_threshold: int = 5
    
    def __post_init__(self):
        if self.required_validations is None:
            self.required_validations = [
                "trial_balance",
                "cash_balance_positive",
                "ar_aging"
            ]


@dataclass
class NotificationConfig:
    """Notification configuration settings"""
    enabled: bool = False
    email_smtp_server: str = ""
    email_port: int = 587
    email_username: str = ""
    email_password: str = ""
    email_recipients: list = None
    slack_webhook_url: str = ""
    teams_webhook_url: str = ""
    
    def __post_init__(self):
        if self.email_recipients is None:
            self.email_recipients = []


class ConfigManager:
    """Manages configuration for the month-end close automation suite"""
    
    def __init__(self, config_file: str = "config.json"):
        self.config_file = config_file
        self.config_dir = Path(config_file).parent
        self.logger = logging.getLogger(__name__)
        
        # Default configuration
        self.database = DatabaseConfig()
        self.logging = LoggingConfig()
        self.automation = AutomationConfig()
        self.reports = ReportConfig()
        self.validation = ValidationConfig()
        self.notifications = NotificationConfig()
        
        # Load configuration if file exists
        self.load_config()
        
        # Ensure directories exist
        self._create_directories()
    
    def load_config(self) -> bool:
        """Load configuration from file"""
        if not os.path.exists(self.config_file):
            self.logger.info(f"Configuration file {self.config_file} not found, using defaults")
            return False
        
        try:
            with open(self.config_file, 'r') as f:
                config_data = json.load(f)
            
            # Update configuration objects
            if 'database' in config_data:
                self._update_dataclass(self.database, config_data['database'])
            
            if 'logging' in config_data:
                self._update_dataclass(self.logging, config_data['logging'])
            
            if 'automation' in config_data:
                self._update_dataclass(self.automation, config_data['automation'])
            
            if 'reports' in config_data:
                self._update_dataclass(self.reports, config_data['reports'])
            
            if 'validation' in config_data:
                self._update_dataclass(self.validation, config_data['validation'])
            
            if 'notifications' in config_data:
                self._update_dataclass(self.notifications, config_data['notifications'])
            
            self.logger.info("Configuration loaded successfully")
            return True
        
        except Exception as e:
            self.logger.error(f"Error loading configuration: {str(e)}")
            return False
    
    def save_config(self) -> bool:
        """Save current configuration to file"""
        try:
            config_data = {
                'database': self._dataclass_to_dict(self.database),
                'logging': self._dataclass_to_dict(self.logging),
                'automation': self._dataclass_to_dict(self.automation),
                'reports': self._dataclass_to_dict(self.reports),
                'validation': self._dataclass_to_dict(self.validation),
                'notifications': self._dataclass_to_dict(self.notifications)
            }
            
            # Create config directory if it doesn't exist
            os.makedirs(self.config_dir, exist_ok=True)
            
            with open(self.config_file, 'w') as f:
                json.dump(config_data, f, indent=4)
            
            self.logger.info(f"Configuration saved to {self.config_file}")
            return True
        
        except Exception as e:
            self.logger.error(f"Error saving configuration: {str(e)}")
            return False
    
    def _update_dataclass(self, obj, data: Dict[str, Any]):
        """Update dataclass object with dictionary data"""
        for key, value in data.items():
            if hasattr(obj, key):
                setattr(obj, key, value)
    
    def _dataclass_to_dict(self, obj) -> Dict[str, Any]:
        """Convert dataclass object to dictionary"""
        result = {}
        for field_name in obj.__dataclass_fields__:
            result[field_name] = getattr(obj, field_name)
        return result
    
    def _create_directories(self):
        """Create necessary directories if they don't exist"""
        directories = [
            self.database.backup_path,
            self.logging.file_path,
            self.reports.output_path
        ]
        
        for directory in directories:
            if directory:
                os.makedirs(directory, exist_ok=True)
    
    def get_database_path(self) -> str:
        """Get the full database path"""
        return os.path.abspath(self.database.path)
    
    def get_log_file_path(self) -> str:
        """Get the full log file path"""
        log_filename = f"month_end_automation_{datetime.now().strftime('%Y%m%d')}.log"
        return os.path.join(self.logging.file_path, log_filename)
    
    def get_report_output_path(self, filename: str) -> str:
        """Get the full report output path"""
        return os.path.join(self.reports.output_path, filename)
    
    def get_backup_path(self, filename: str) -> str:
        """Get the full backup path"""
        return os.path.join(self.database.backup_path, filename)
    
    def update_from_env(self):
        """Update configuration from environment variables"""
        env_mappings = {
            'ACCOUNTING_DB_PATH': ('database', 'path'),
            'LOG_LEVEL': ('logging', 'level'),
            'AUTO_RUN_JOURNAL': ('automation', 'auto_run_journal_entries'),
            'AUTO_RUN_DEPRECIATION': ('automation', 'auto_run_depreciation'),
            'REPORT_FORMAT': ('reports', 'output_format'),
            'REPORT_OUTPUT_PATH': ('reports', 'output_path'),
            'VALIDATION_TOLERANCE': ('validation', 'tolerance_amount'),
            'EMAIL_RECIPIENTS': ('notifications', 'email_recipients'),
            'SLACK_WEBHOOK': ('notifications', 'slack_webhook_url'),
        }
        
        for env_var, (section, key) in env_mappings.items():
            value = os.getenv(env_var)
            if value is not None:
                obj = getattr(self, section)
                
                # Convert string values to appropriate types
                if key in ['auto_run_journal_entries', 'auto_run_depreciation', 'auto_run_accruals',
                          'auto_generate_reports', 'auto_validate_balances', 'parallel_processing']:
                    value = value.lower() in ('true', '1', 'yes', 'on')
                elif key in ['tolerance_amount', 'tolerance_percentage']:
                    value = float(value)
                elif key in ['max_workers', 'backup_count', 'warning_threshold']:
                    value = int(value)
                elif key == 'email_recipients':
                    value = [email.strip() for email in value.split(',')]
                
                setattr(obj, key, value)
                self.logger.info(f"Updated {section}.{key} from environment variable")
    
    def validate_config(self) -> Dict[str, list]:
        """Validate configuration settings"""
        errors = []
        warnings = []
        
        # Database validation
        if not self.database.path:
            errors.append("Database path cannot be empty")
        
        # Logging validation
        if self.logging.level not in ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']:
            errors.append(f"Invalid logging level: {self.logging.level}")
        
        if self.logging.max_file_size <= 0:
            errors.append("Log file max size must be positive")
        
        # Reports validation
        if self.reports.output_format not in ['CSV', 'EXCEL', 'PDF']:
            warnings.append(f"Unsupported report format: {self.reports.output_format}")
        
        if self.reports.decimal_places < 0 or self.reports.decimal_places > 6:
            warnings.append("Decimal places should be between 0 and 6")
        
        # Validation validation
        if self.validation.tolerance_amount < 0:
            errors.append("Validation tolerance amount cannot be negative")
        
        if self.validation.tolerance_percentage < 0 or self.validation.tolerance_percentage > 100:
            errors.append("Validation tolerance percentage must be between 0 and 100")
        
        # Automation validation
        if self.automation.max_workers <= 0:
            errors.append("Max workers must be positive")
        
        # Notifications validation
        if self.notifications.enabled:
            if not any([
                self.notifications.email_username,
                self.notifications.slack_webhook_url,
                self.notifications.teams_webhook_url
            ]):
                warnings.append("Notifications enabled but no notification method configured")
        
        return {'errors': errors, 'warnings': warnings}
    
    def create_sample_config(self, filename: str = "config.sample.json"):
        """Create a sample configuration file"""
        sample_config = {
            "database": {
                "path": "accounting.db",
                "backup_path": "backups/",
                "auto_backup": True,
                "connection_timeout": 30
            },
            "logging": {
                "level": "INFO",
                "file_path": "logs/",
                "max_file_size": 10,
                "backup_count": 5,
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            },
            "automation": {
                "auto_run_journal_entries": True,
                "auto_run_depreciation": True,
                "auto_run_accruals": True,
                "auto_generate_reports": True,
                "auto_validate_balances": True,
                "parallel_processing": False,
                "max_workers": 4
            },
            "reports": {
                "output_format": "CSV",
                "output_path": "reports/",
                "include_zero_balances": False,
                "fiscal_year_end": "12-31",
                "currency_symbol": "$",
                "decimal_places": 2
            },
            "validation": {
                "tolerance_amount": 0.01,
                "tolerance_percentage": 0.001,
                "required_validations": [
                    "trial_balance",
                    "cash_balance_positive",
                    "ar_aging"
                ],
                "warning_threshold": 5
            },
            "notifications": {
                "enabled": False,
                "email_smtp_server": "smtp.gmail.com",
                "email_port": 587,
                "email_username": "your-email@company.com",
                "email_password": "your-app-password",
                "email_recipients": [
                    "accounting@company.com",
                    "controller@company.com"
                ],
                "slack_webhook_url": "https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK",
                "teams_webhook_url": "https://company.webhook.office.com/webhookb2/YOUR/TEAMS/WEBHOOK"
            }
        }
        
        try:
            with open(filename, 'w') as f:
                json.dump(sample_config, f, indent=4)
            
            self.logger.info(f"Sample configuration created: {filename}")
            return True
        
        except Exception as e:
            self.logger.error(f"Error creating sample configuration: {str(e)}")
            return False
    
    def reset_to_defaults(self):
        """Reset configuration to default values"""
        self.database = DatabaseConfig()
        self.logging = LoggingConfig()
        self.automation = AutomationConfig()
        self.reports = ReportConfig()
        self.validation = ValidationConfig()
        self.notifications = NotificationConfig()
        
        self.logger.info("Configuration reset to defaults")


# Global configuration instance
config = ConfigManager()


if __name__ == "__main__":
    # Example usage and testing
    import datetime
    
    config_manager = ConfigManager()
    
    # Create sample configuration
    config_manager.create_sample_config()
    
    # Update from environment variables
    config_manager.update_from_env()
    
    # Validate configuration
    validation_results = config_manager.validate_config()
    
    if validation_results['errors']:
        print("Configuration errors:")
        for error in validation_results['errors']:
            print(f"  - {error}")
    
    if validation_results['warnings']:
        print("Configuration warnings:")
        for warning in validation_results['warnings']:
            print(f"  - {warning}")
    
    # Save configuration
    config_manager.save_config()
    
    print("Configuration management test completed")