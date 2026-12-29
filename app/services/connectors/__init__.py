"""OOP Data Source Connectors inheriting from BaseConnector."""

from app.services.connectors.base import BaseConnector
from app.services.connectors.canvas_um import CanvasUMConnector
from app.services.connectors.enable_banking import EnableBankingConnector
from app.services.connectors.gitlab_um import GitLabUMConnector
from app.services.connectors.icloud_calendar import ICloudCalendarConnector
from app.services.connectors.mail_sync import MailSyncConnector

__all__ = [
    "BaseConnector",
    "ICloudCalendarConnector",
    "CanvasUMConnector",
    "GitLabUMConnector",
    "MailSyncConnector",
    "EnableBankingConnector",
]
