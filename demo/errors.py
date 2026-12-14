class PlanInvalid(ValueError):
    """Kế hoạch JSON không đúng hợp đồng hoặc nằm ngoài danh mục."""


class ModelUnavailable(RuntimeError):
    def __init__(self, message, attempts=()):
        super().__init__(message)
        self.attempts = list(attempts)


class DataUnavailable(RuntimeError):
    """Nguồn số liệu không đọc được an toàn."""


class RejectedSQL(ValueError):
    """Câu lệnh không phải SELECT từ template."""
