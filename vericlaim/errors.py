class VeriClaimError(Exception):
    """Base error for the MVP."""


class InvalidInputError(VeriClaimError):
    """The input dossier cannot be normalized."""


class ExtractionError(VeriClaimError):
    """A supported attachment could not be read or parsed."""
