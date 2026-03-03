import logging
from typing import Any, Dict, Callable

logger = logging.getLogger(__name__)

_registry: Dict[str, Callable] = {}


def register(name: str):
    """
    Decorator to register a function as an executable action.
    
    Usage:
        @register("send-alerts")
        async def my_action(message: str, **kwargs):
            ...
    """
    def decorator(fn: Callable):
        _registry[name] = fn
        logger.debug(f"Registered action: {name}")
        return fn
    return decorator


async def execute(action: str, params: Dict[str, Any]) -> Any:
    """
    Execute a registered action by name with the given params.
    
    Args:
        action: Name of the registered action
        params: Dictionary of parameters to pass to the action
        
    Returns:
        Result from the action function
        
    Raises:
        ValueError: If action is not registered
    """
    if action not in _registry:
        available = list(_registry.keys())
        raise ValueError(f"Unknown action: '{action}'. Available: {available}")
    
    fn = _registry[action]
    logger.info(f"Executing action: {action} with params: {params}")
    return await fn(**params)


def get_registered_actions() -> list:
    """Return list of all registered action names."""
    return list(_registry.keys())
