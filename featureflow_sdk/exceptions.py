class FeatureFlowError(Exception):
    """Base SDK exception."""


class ConfigurationError(FeatureFlowError):
    """Raised when the server returns a malformed configuration snapshot."""


class AuthenticationError(FeatureFlowError):
    """Raised when the SDK key is rejected by the control plane."""
