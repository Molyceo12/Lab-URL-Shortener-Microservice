"""Logging listener for circuit-breaker state transitions."""

import logging

import pybreaker

logger = logging.getLogger(__name__)


class LogListener(pybreaker.CircuitBreakerListener):
    """Log circuit-breaker state transitions."""

    def state_change(
        self,
        cb: pybreaker.CircuitBreaker,
        old_state: pybreaker.CircuitBreakerState | None,
        new_state: pybreaker.CircuitBreakerState,
    ) -> None:
        """Log when the circuit opens or closes."""
        if new_state.name == pybreaker.STATE_OPEN:
            logger.warning("Circuit %s opened", cb.name)
        elif (
            old_state is not None
            and old_state.name != pybreaker.STATE_CLOSED
            and new_state.name == pybreaker.STATE_CLOSED
        ):
            logger.info("Circuit %s closed", cb.name)
