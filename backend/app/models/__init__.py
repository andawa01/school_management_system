# Import academic models.
from app.models.academics import (
    AcademicTerm,
    AcademicYear,
    ClassSection,
    GradeLevel,
    Room,
    Subject,
)
from app.models.assessment import (
    Assessment,
    ExamResult,
    GradingScale,
    GradingScaleLevel,
    ResultCorrectionRequest,
    ResultRevision,
)
from app.models.attendance import (
    AttendanceCorrectionRequest,
    AttendanceRecord,
    AttendanceSession,
)
from app.models.base import Base
from app.models.communications import (
    AcademicEvent,
    Announcement,
    AnnouncementAudience,
    Notification,
    NotificationDeliveryAttempt,
    NotificationOutbox,
    NotificationPreference,
    NotificationTemplate,
)

# Import document models.
from app.models.documents import StaffDocument, StoredFile, StudentDocument

# Import enrollment models.
from app.models.enrollment import (
    ClassPlacement,
    ClassTeacherAssignment,
    Enrollment,
    PromotionDecision,
)

# Import finance models.
from app.models.finance import (
    FeeCategory,
    FeeDiscount,
    FeeStructure,
    FeeStructureItem,
    FinanceCounter,
    Invoice,
    InvoiceAdjustment,
    InvoiceItem,
    Payment,
    PaymentAdjustmentRequest,
    PaymentAllocation,
    PaymentMethod,
    PaymentReversal,
    PaymentReversalAllocation,
    PaymentTransaction,
    Refund,
    RefundAllocation,
)

# Import identity models.
from app.models.identity import (
    Permission,
    Person,
    Role,
    RolePermission,
    User,
    UserRoleAssignment,
)

# Import operations models.
from app.models.operations import BackupRecord, RestoreTestRecord

# Import people models.
from app.models.people import (
    AdmissionNumberCounter,
    Department,
    Guardian,
    Staff,
    Student,
    StudentGuardian,
)

# Import report models.
from app.models.reports import ReportExport, SavedReportFilter

# Import security models.
from app.models.security import (
    AuditLog,
    LoginAttempt,
    MfaRecoveryCode,
    PasswordResetToken,
    RefreshToken,
    UserMfaMethod,
    UserSession,
)

# Import settings models.
from app.models.settings import SchoolSettings, SystemSetting

# Import timetable models.
from app.models.timetable import ClassSubjectAssignment, TimetableSlot

__all__ = [
    "Base",
    "Person",
    "User",
    "Role",
    "Permission",
    "UserRoleAssignment",
    "RolePermission",
    "UserSession",
    "RefreshToken",
    "LoginAttempt",
    "UserMfaMethod",
    "MfaRecoveryCode",
    "PasswordResetToken",
    "AuditLog",
    "SchoolSettings",
    "SystemSetting",
    "AcademicEvent",
    "Announcement",
    "ReportExport",
    "SavedReportFilter",
    "BackupRecord",
    "RestoreTestRecord",
    "AnnouncementAudience",
    "Notification",
    "NotificationDeliveryAttempt",
    "NotificationOutbox",
    "NotificationPreference",
    "NotificationTemplate",
    "AcademicYear",
    "AcademicTerm",
    "GradeLevel",
    "ClassSection",
    "Subject",
    "Room",
    "Student",
    "Guardian",
    "StudentGuardian",
    "AdmissionNumberCounter",
    "Department",
    "Staff",
    "StoredFile",
    "StudentDocument",
    "StaffDocument",
    "Enrollment",
    "ClassPlacement",
    "ClassTeacherAssignment",
    "PromotionDecision",
    "ClassSubjectAssignment",
    "TimetableSlot",
    "AttendanceSession",
    "AttendanceRecord",
    "AttendanceCorrectionRequest",
    "GradingScale",
    "GradingScaleLevel",
    "Assessment",
    "ExamResult",
    "ResultCorrectionRequest",
    "ResultRevision",
    "FeeCategory",
    "FeeDiscount",
    "FeeStructure",
    "FeeStructureItem",
    "FinanceCounter",
    "Invoice",
    "InvoiceAdjustment",
    "InvoiceItem",
    "Payment",
    "PaymentAdjustmentRequest",
    "PaymentAllocation",
    "PaymentMethod",
    "PaymentReversal",
    "PaymentReversalAllocation",
    "PaymentTransaction",
    "Refund",
    "RefundAllocation",
]
