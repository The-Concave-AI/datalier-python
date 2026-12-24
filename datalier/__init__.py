from .errors import (AuthenticationError, ConflictError, ConnectionFailed, DatalierError, InsufficientCreditsError,
                     NotFoundError, PermissionDeniedError, RateLimitError, ServerError, ValidationError, WaitTimeout)
from ._http import Download
from .client import DatalierClient, DatasetInfo, QualityInfo, ModelInfo

# short name: from datalier import Client
Client = DatalierClient

# backwards-compat alias
JobInfo = ModelInfo

from ._version import __version__
__all__ = ["Client", "AuthenticationError", "ConflictError", "ConnectionFailed", "DatalierError", "InsufficientCreditsError", "NotFoundError",
           "PermissionDeniedError", "RateLimitError", "ServerError", "ValidationError", "WaitTimeout", "Download", "DatalierClient", "DatasetInfo", "QualityInfo", "ModelInfo", "JobInfo"]