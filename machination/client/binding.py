from __future__ import annotations

import functools
import logging
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Concatenate, Generic, NamedTuple, ParamSpec, Self, TypeVar

if TYPE_CHECKING:
    from playwright.async_api import BrowserContext, Frame, Page


P = ParamSpec("P")
S = TypeVar("S")
T = TypeVar("T")


class BindingContext(NamedTuple):
    """Context attributes for calls from a browser context."""

    context: BrowserContext
    page: Page
    frame: Frame


def log_errors(func: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    """Log all errors raised by the decorated function to stdout."""

    @functools.wraps(func)
    async def func_with_logging(*args: P.args, **kwargs: P.kwargs) -> T:
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logging.exception("Error while running callback", exc_info=e)
            raise

    return func_with_logging


def wrap_binding_context(
    self: S,
    func: Callable[Concatenate[S, BindingContext, P], Awaitable[T]],
) -> Callable[Concatenate[Any, P], Awaitable[T]]:
    """Python side for a machination callback function.

    This decorator ensures that errors raised in the decorated function are logged and adds additional
    type information."""

    @functools.wraps(func)
    @log_errors
    async def func_wrapped(ctx: Any, /, *args: P.args, **kwargs: P.kwargs) -> T:
        ctx = BindingContext(**ctx)
        return await func(self, ctx, *args, **kwargs)

    return func_wrapped


Serializable = str | int | float | None


class Binding(Generic[S]):
    """Python method callable from JavaScript."""

    def __init__(
        self, func: Callable[Concatenate[S, BindingContext, P], Awaitable[T]], *, handle: bool = False
    ) -> None:
        self.func = func
        self.handle = handle
        self.name: str | None = None

    @staticmethod
    def where(
        *, name: str | None = None, handle: bool = False
    ) -> Callable[[Callable[Concatenate[S, BindingContext, P], Awaitable[T]]], Binding[S]]:
        """Initialize a binding with additional parameters."""

        def decorator(func: Callable[Concatenate[S, BindingContext, P], Awaitable[T]]) -> Binding[S]:
            binding = Binding(func, handle=handle)
            binding.name = name
            return binding

        return decorator

    async def register(self, holder: S, ctx: BrowserContext | Page) -> None:
        """Register this Binding in the given BrowserContext or Page."""
        if self.name is not None:
            await ctx.expose_binding("_" + self.name, wrap_binding_context(holder, self.func), handle=self.handle)
        else:
            raise ValueError

    def __set_name__(self, owner: type, name: str) -> None:
        if self.name is None:
            self.name = name


class BindingProvider:
    """Class that can contain JavaScript bindings to register in a browser context."""

    __bindings: tuple[Binding[Self], ...] = ()

    def __init__(self, ctx: BrowserContext) -> None:
        super().__init__()
        self._ctx = ctx

    async def register(self) -> None:
        """Register all bindings provided by this class."""
        await self._register_bindings(self._ctx)

    async def _register_bindings(self, ctx: BrowserContext) -> None:
        for base in type(self).__mro__:
            bindings = getattr(base, "_BindingProvider__bindings", [])
            for binding in bindings:
                await binding.register(self, ctx)

    @classmethod
    def __init_subclass__(cls: type[BindingProvider], /, js_hook_prefix: str = "__machination_", **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        # search for bindings in the class dict
        bindings = {}
        for k, v in cls.__dict__.items():
            if isinstance(v, Binding):
                bindings[k] = v
        cls.__bindings = tuple(bindings.values())
