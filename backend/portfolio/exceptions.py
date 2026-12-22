class PortfolioError(Exception):
    pass


class ValidationError(PortfolioError, ValueError):
    pass


class DuplicateTransactionError(PortfolioError):
    pass


class InsufficientHoldingError(PortfolioError):
    pass


class MarketPriceError(PortfolioError):
    pass


class MarketDataUnavailableError(MarketPriceError):
    """The external price store could not serve a read request."""

    def __init__(self, message: str, *, reason: str = "unavailable") -> None:
        super().__init__(message)
        self.reason = reason


class ConcurrentPortfolioUpdate(PortfolioError):
    """A portfolio changed after the caller read its version; retry safely."""


class InsufficientCashError(PortfolioError):
    pass


class PortfolioAlreadyExists(PortfolioError, ValueError):
    pass


class PortfolioStateConflict(PortfolioError, ValueError):
    pass
