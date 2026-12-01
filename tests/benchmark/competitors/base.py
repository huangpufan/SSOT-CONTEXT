"""Public adapter contract. Each install targets one fresh benchmark fixture."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class InstallReceipt:
    adapter: str
    tier: str
    pinned_ref: str
    installed_ok: bool = False
    index_build_seconds: float = 0.0
    instruction_bytes: int = 0
    # Source bytes of catalog name/description fields, before host serialization.
    skill_catalog_bytes: int = 0
    extra_ro_binds: tuple[Path, ...] = ()
    extra_env_path: tuple[Path, ...] = ()
    notes: dict = field(default_factory=dict)


@dataclass
class UsageLedger:
    """Adapter-side work only. The native host separately meters agent calls."""
    extra_input_tokens: int = 0
    extra_cached_tokens: int = 0
    extra_output_tokens: int = 0
    extra_calls: int = 0
    index_seconds: float = 0.0
    unmetered_components: tuple[str, ...] = ()


class BaseAdapter(ABC):
    name: str
    tier: str
    pinned_ref: str

    def available(self) -> bool:
        return True

    @abstractmethod
    def install_and_wire(self, repo: Path, meta: dict, host: str, log_dir: Path, *,
                         bundle: Path | None = None, state_dir: Path | None = None) -> InstallReceipt:
        """Install for this host and return the actual treatment and mount requirements."""

    @abstractmethod
    def healthcheck(self, repo: Path, receipt: InstallReceipt) -> tuple[bool, str]:
        """Probe the installed arm without a model call."""

    def meter_extra_tokens(self, repo: Path, receipt: InstallReceipt) -> UsageLedger:
        return UsageLedger(index_seconds=receipt.index_build_seconds)
