class SubmissionValidationError(Exception):
    def __init__(self, details: list[str]) -> None:
        super().__init__("Submission validation failed")
        self.details = details
