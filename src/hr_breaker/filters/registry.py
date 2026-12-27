from typing import ClassVar

from hr_breaker.filters.base import BaseFilter


class FilterRegistry:
    """Registry for filter plugins."""

    _filters: ClassVar[dict[str, type[BaseFilter]]] = {}

    @classmethod
    def register(cls, filter_class: type[BaseFilter]) -> type[BaseFilter]:
        """Decorator to register a filter class."""
        cls._filters[filter_class.name] = filter_class
        return filter_class

    @classmethod
    def get(cls, name: str) -> type[BaseFilter] | None:
        return cls._filters.get(name)

    @classmethod
    def all(cls) -> list[type[BaseFilter]]:
        return list(cls._filters.values())

    @classmethod
    def names(cls) -> list[str]:
        return list(cls._filters.keys())
